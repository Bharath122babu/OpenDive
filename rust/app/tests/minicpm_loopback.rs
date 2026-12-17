#![cfg(feature="live-minicpm")]
use opensky_rust::minicpm_transport::{run,Command,Event};
use futures_util::{SinkExt,StreamExt};
use serde_json::{json,Value};
use tokio::{io::{AsyncReadExt,AsyncWriteExt},net::TcpListener,sync::mpsc,time::{timeout,Duration}};
use tokio_tungstenite::{accept_async,tungstenite::Message};
use base64::{engine::general_purpose::STANDARD,Engine};
#[tokio::test(flavor="current_thread")]
async fn live_transport_round_trip(){
 timeout(Duration::from_secs(12),async {
    let listener=TcpListener::bind("127.0.0.1:0").await.unwrap();let port=listener.local_addr().unwrap().port();
    let server=tokio::spawn(async move {
        let (mut http,_)=listener.accept().await.unwrap();let mut req=Vec::new();
        while !req.ends_with(b"\r\n\r\n"){let mut b=[0];http.read_exact(&mut b).await.unwrap();req.push(b[0]);assert!(req.len()<8192);}
        let req=String::from_utf8(req).unwrap();assert!(req.starts_with("GET /health "));assert!(!req.to_ascii_lowercase().contains("authorization:"));
        let body=r#"{"status":"ok","engine":"comni","opensky_local":true}"#;
        http.write_all(format!("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",body.len()).as_bytes()).await.unwrap();drop(http);
        let (tcp,_)=listener.accept().await.unwrap();let mut ws=accept_async(tcp).await.unwrap();
        let init:Value=serde_json::from_str(ws.next().await.unwrap().unwrap().to_text().unwrap()).unwrap();assert_eq!(init,json!({"type":"session.init","payload":{"mode":"full_duplex","use_tts":false}}));
        ws.send(Message::Text(json!({"type":"session.created","mode":"full_duplex"}).to_string().into())).await.unwrap();
        let data:Value=serde_json::from_str(ws.next().await.unwrap().unwrap().to_text().unwrap()).unwrap();assert_eq!(data["type"],"input.append");assert_eq!(data["input"]["video_frames"],json!(["YWJj"]));assert_eq!(STANDARD.decode(data["input"]["audio"].as_str().unwrap()).unwrap(),vec![0u8;64000]);
        let response=json!({"type":"response.output.delta","response_id":"a","text":"caption"});ws.send(Message::Text(response.to_string().into())).await.unwrap();
        ws.send(Message::Text(json!({"type":"response.done","response_id":"a","text":"caption"}).to_string().into())).await.unwrap();
        assert!(matches!(ws.next().await,Some(Ok(Message::Close(_)))|None));
    });
    let (commands,rx)=mpsc::channel(64);let (tx,mut events)=mpsc::channel(16);
    let actor=tokio::spawn(run(json!({"OPENSKY_MINICPM_PORT":port.to_string()}),rx,tx));
    assert_eq!(events.recv().await,Some(Event::Ready));
    for _ in 0..50{commands.send(Command::Audio(vec![0;640])).await.unwrap();}
    assert_eq!(events.recv().await,Some(Event::Capture{id:0,background:true}));
    commands.send(Command::Frame{id:0,result:Ok("data:image/jpeg;base64,YWJj".into())}).await.unwrap();
    assert_eq!(events.recv().await,Some(Event::Done("caption".into())));
    commands.send(Command::Close).await.unwrap();assert_eq!(events.recv().await,Some(Event::Closed));
    actor.await.unwrap();server.await.unwrap();
 }).await.expect("loopback integration deadline");
}
