//! Loopback-only MiniCPM transport. A single bounded writer owns the sink;
//! the session actor can process reads and control commands during writes.
//! Callers own capture consent and must use a bounded command channel.
use crate::{local_services::endpoint, minicpm::{Effect, Session, MAX_PAYLOAD}, local_http::LocalHttp};
use futures_util::{stream::SplitSink, SinkExt, StreamExt};
use serde_json::Value;
use std::{sync::Arc,time::Duration};
use tokio::{net::TcpStream, sync::{mpsc,Semaphore,OwnedSemaphorePermit}, task::JoinHandle, time::{timeout, Instant, sleep_until}};
use tokio_tungstenite::{client_async_with_config, tungstenite::{Message, protocol::WebSocketConfig}, WebSocketStream};

#[derive(Debug)]
pub enum Command { Audio(Vec<u8>), Frame { id: u64, result: Result<String,String> }, Ask, Interrupt, Close }
#[derive(Debug,PartialEq)]
pub enum Event { Ready, Capture { id:u64, background:bool }, Done(String), Cancel, Error(String), Closed }
type Socket=WebSocketStream<TcpStream>;
const OUTBOUND_BYTES:usize=MAX_PAYLOAD;
const LAG:&str="MiniCPM is falling behind. Close other models and try again.";

async fn connect(env:&Value)->Result<Socket,String>{
    let base=endpoint("minicpm",env)?;
    LocalHttp::new(env.clone())?.ready("minicpm").await?;
    let host=base.strip_prefix("http://").ok_or("Invalid local endpoint")?;
    let ws=async {
        let tcp=TcpStream::connect(host).await.map_err(|_|())?;
        let cfg=WebSocketConfig::default().max_message_size(Some(MAX_PAYLOAD)).max_frame_size(Some(MAX_PAYLOAD));
        client_async_with_config(format!("ws://{host}/backend"),tcp,Some(cfg)).await.map(|(socket,_)|socket).map_err(|_|())
    };
    timeout(Duration::from_secs(6),ws).await.ok().and_then(Result::ok).ok_or_else(||"MiniCPM connection failed. Check the local server.".into())
}

// Byte permits remain held while a message is queued AND being written.
enum Wire { Text(String,OwnedSemaphorePermit), Close }
struct Writer(JoinHandle<Result<(),String>>);
impl Drop for Writer {fn drop(&mut self){self.0.abort();}}
async fn write_loop(mut sink:SplitSink<Socket,Message>,mut rx:mpsc::Receiver<Wire>)->Result<(),String>{
    while let Some(msg)=rx.recv().await {
        match msg {
            Wire::Text(text,_permit)=>{
                timeout(Duration::from_secs(2),sink.send(Message::Text(text.into()))).await
                    .map_err(|_|LAG.to_owned())?.map_err(|_|"MiniCPM connection failed. Check the local server.".to_owned())?;
            },
            Wire::Close=>{
                let _=timeout(Duration::from_millis(500),sink.close()).await;
                return Ok(());
            }
        }
    }
    Ok(())
}
fn publish(tx:&mpsc::Sender<Event>,event:Event)->Result<(),String>{
    // Do not wait behind a stalled host. Dropping the event sender signals
    // termination even if no terminal Event can fit in its queue.
    tx.try_send(event).map_err(|_|"MiniCPM event consumer disconnected or stalled.".into())
}
fn effects(wire:&mpsc::Sender<Wire>,budget:&Arc<Semaphore>,tx:&mpsc::Sender<Event>,out:Vec<Effect>)->Result<(),String>{
    for e in out {
        let event=match e {
            Effect::Send(v)=>{
                let text=v.to_string();
                if text.len()>MAX_PAYLOAD{return Err(LAG.into());}
                let permit=budget.clone().try_acquire_many_owned(text.len() as u32).map_err(|_|LAG.to_owned())?;
                wire.try_send(Wire::Text(text,permit)).map_err(|_|LAG.to_owned())?;
                continue;
            },
            Effect::Close=>{wire.try_send(Wire::Close).map_err(|_|LAG.to_owned())?;continue;},
            Effect::Ready=>Event::Ready,Effect::Capture{id,background}=>Event::Capture{id,background},
            Effect::Done(s)=>Event::Done(s),Effect::Cancel=>Event::Cancel,Effect::Error(s)=>Event::Error(s),
        };
        publish(tx,event)?;
    }Ok(())
}

/// Use bounded input channels. `Interrupt` preserves the original MiniCPM
/// semantics (host notification, not a remote cancellation acknowledgement).
/// Dropping the future aborts its writer task; no detached I/O survives.
pub async fn run(env:Value,mut rx:mpsc::Receiver<Command>,tx:mpsc::Sender<Event>){
    let mut session=Session::default();
    let startup=connect(&env);tokio::pin!(startup);
    let socket=loop {
        tokio::select! {
            result=&mut startup=>match result {Ok(ws)=>break ws,Err(e)=>{let _=publish(&tx,Event::Error(e));let _=publish(&tx,Event::Closed);return;}},
            command=rx.recv()=>match command {
                None|Some(Command::Close)=>{let _=publish(&tx,Event::Closed);return;},
                Some(Command::Ask)=>{for e in session.ask(){if let Effect::Done(s)=e{if publish(&tx,Event::Done(s)).is_err(){return;}}}},
                Some(Command::Interrupt)=>{if publish(&tx,Event::Cancel).is_err(){return;}},
                _=>{},
            },
            _=tx.closed()=>return,
        }
    };
    let (sink,mut reader)=socket.split();
    let (wire,wire_rx)=mpsc::channel(4);
    let budget=Arc::new(Semaphore::new(OUTBOUND_BYTES));
    let mut writer=Writer(tokio::spawn(write_loop(sink,wire_rx)));
    let deadline=Instant::now()+Duration::from_secs(90);
    if let Err(e)=effects(&wire,&budget,&tx,session.open()) {let _=publish(&tx,Event::Error(e));let _=publish(&tx,Event::Closed);return;}
    let mut writer_finished=false;
    let mut graceful=false;
    while !session.closed() {
        let out=tokio::select! {
            command=rx.recv()=>match command {
                Some(Command::Audio(bytes))=>session.audio(&bytes,OUTBOUND_BYTES-budget.available_permits()),
                Some(Command::Frame{id,result})=>session.frame(id,result),
                Some(Command::Ask)=>session.ask(),Some(Command::Interrupt)=>session.interrupt(),
                None|Some(Command::Close)=>session.close(),
            },
            incoming=reader.next()=>match incoming {
                Some(Ok(Message::Text(raw)))=>session.receive(raw.as_str()),
                Some(Ok(Message::Binary(raw)))=>match std::str::from_utf8(&raw){Ok(s)=>session.receive(s),Err(_)=>session.fail("Unexpected MiniCPM reply.")},
                Some(Ok(Message::Close(_)))|None=>session.socket_closed(),
                Some(Err(_))=>session.socket_error(),
                Some(Ok(_))=>vec![],
            },
            result=&mut writer.0=>{
                writer_finished=true;
                let error=match result {Ok(Err(e))=>e,_=>"MiniCPM writer stopped.".into()};
                let _=publish(&tx,Event::Error(error));break;
            },
            _=sleep_until(deadline), if !session.connected()=>session.timeout(),
            _=tx.closed()=>break,
        };
        if let Err(e)=effects(&wire,&budget,&tx,out) {let _=publish(&tx,Event::Error(e));break;}
        if session.closed(){graceful=true;}
    }
    drop(wire);
    // Don't wait for a queue of media when the user closes. The normal path
    // flushes a close frame, but an overloaded writer is aborted promptly.
    if graceful && !writer_finished {let _=timeout(Duration::from_millis(500),&mut writer.0).await;}
    drop(writer);
    let _=publish(&tx,Event::Closed);
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    #[tokio::test(flavor="current_thread")]
    async fn byte_budget_counts_queued_and_inflight_messages(){
        let (wire,mut rx)=mpsc::channel(4);let (tx,_events)=mpsc::channel(2);
        let budget=Arc::new(Semaphore::new(OUTBOUND_BYTES));
        let payload=json!({"audio":"A".repeat(700_000)});
        effects(&wire,&budget,&tx,vec![Effect::Send(payload.clone())]).unwrap();
        assert!(budget.available_permits()<OUTBOUND_BYTES-700_000);
        let in_flight=rx.recv().await.unwrap();
        assert!(effects(&wire,&budget,&tx,vec![Effect::Send(payload.clone())]).is_err());
        drop(in_flight);assert_eq!(budget.available_permits(),OUTBOUND_BYTES);
        effects(&wire,&budget,&tx,vec![Effect::Send(payload)]).unwrap();
    }
    #[tokio::test(flavor="current_thread")]
    async fn full_event_channel_fails_immediately(){
        let (tx,_rx)=mpsc::channel(1);publish(&tx,Event::Ready).unwrap();assert!(publish(&tx,Event::Cancel).is_err());
    }
}
