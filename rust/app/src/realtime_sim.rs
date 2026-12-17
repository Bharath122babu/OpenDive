//! Offline stateful port of app/realtime.js. The host supplies explicit frame,
//! action, clock and socket events; effects are JSON records, never executed.
//! Scope: documented simulation input domain, not a live WebSocket client.
use crate::{commands, updates::truthy};
use base64::{engine::general_purpose::STANDARD, Engine};
use serde_json::{json, Value};
use std::collections::{BTreeMap,VecDeque};
fn text(v: &Value) -> &str { v.as_str().unwrap_or("") }
#[derive(Clone)]
struct Frame { generation: u64, preview: bool, text: Value, at: u64, finished: bool }
struct Action { generation: u64, call: Value, finished: bool }
struct Continuation { generation: u64, calls: VecDeque<Value>, waiting: Option<usize> }
#[derive(Default)]
struct Model {
    hardened: bool, model: String, generation: u64, closed: bool, pending: bool, opened: bool,
    queued: Vec<Value>, rounds: Option<u64>, speaking: Option<u64>, id: Value,
    started: Value, started_idx: Option<usize>, reply: String, frames: BTreeMap<usize,Frame>, next_frame:usize,
    actions: BTreeMap<usize,Action>, next_action:usize, now: u64, timer: Option<u64>, preview: Option<(Value,u64)>,
    uploaded: Value, effects: Vec<Value>, continuation: Option<Continuation>,
}
fn encode_uri_component(value: &str) -> String {
    let mut out=String::new();
    for b in value.bytes() {
        if b.is_ascii_alphanumeric() || b"-_.!~*'()".contains(&b) { out.push(b as char); }
        else { out.push_str(&format!("%{b:02X}")); }
    }
    out
}
impl Model {
    fn new(q: &Value, hardened: bool) -> Self {
        let mut m = Self { hardened, model: text(&q["model"]).to_owned(), ..Self::default() };
        m.emit("connect",json!({"url":format!("wss://api.openai.com/v1/realtime?model={}",encode_uri_component(&m.model)),"options":{"headers":{"Authorization":"Bearer fake-key"},"perMessageDeflate":false,"handshakeTimeout":10000}}));
        m
    }
    fn emit(&mut self, kind: &str, value: Value) { self.effects.push(json!({"kind":kind,"value":value})); }
    fn snapshot(&mut self) -> Value {
        json!({"effects":std::mem::take(&mut self.effects),"state":{
            "generation":self.generation,"closed":self.closed,"pending":self.pending,
            "queued":self.queued.len(),"rounds":self.rounds,"speaking":self.speaking,
            "id":self.id,"started":self.started}})
    }
    fn send(&mut self, msg: Value) {
        if self.closed {return;}
        if self.opened {self.emit("send",msg);}
        else if self.queued.len()<500 {self.queued.push(msg);}
        else {self.fail("Connection timed out.");}
    }
    fn stop_preview(&mut self) { self.speaking=None; self.preview=None; self.uploaded=Value::Null; self.timer=None; }
    fn close(&mut self) {self.closed=true;self.generation+=1;self.stop_preview();self.opened=false;self.emit("socket_close",Value::Null);}
    fn fail(&mut self,error:&str) {if !self.closed {self.close();self.emit("error",json!(error));}}
    fn interrupt(&mut self) {self.generation+=1;self.stop_preview();if self.pending {self.send(json!({"type":"response.cancel"}));self.pending=false;}self.emit("cancel",Value::Null);}
    fn capture(&mut self, preview:bool, text:Value) {
        if self.hardened && (self.closed || self.frames.len()>=16) {if !self.closed{self.fail("Too many pending captures");}return;}
        if !preview {self.emit("arm",Value::Null);self.emit("status",json!("Looking…"));}
        let i=self.next_frame;self.next_frame+=1;
        self.emit("frame",json!({"id":i}));
        self.frames.insert(i,Frame{generation:self.generation,preview,text,at:self.now,finished:false});
    }
    fn request(&mut self) {self.id=Value::Null;self.started=Value::Null;self.started_idx=None;self.pending=true;self.reply.clear();self.send(json!({"type":"response.create","response":{"metadata":{"turn":self.generation.to_string()}}}));self.emit("status",json!("Thinking…"));}
    fn image(&mut self, frame:Value, text:Value) {
        let mut content=vec![json!({"type":"input_image","image_url":frame})];
        if truthy(&text) {content.push(json!({"type":"input_text","text":text}));}
        self.send(json!({"type":"conversation.item.create","item":{"type":"message","role":"user","content":content}}));
    }
    fn frame(&mut self,e:&Value)->Result<(),String> {
        let i=e["id"].as_u64().ok_or("Invalid frame id")? as usize;
        let Some(slot)=self.frames.get_mut(&i) else {return if self.hardened && i<self.next_frame {Ok(())} else {Err("Unknown frame id".into())};};
        if slot.finished{return if self.hardened{Ok(())}else{Err("Duplicate frame completion".into())};}
        slot.finished=true;let f=slot.clone();
        let value=e["value"].clone();
        if f.preview {
            if self.speaking!=Some(f.generation){return Ok(());}
            if let Some(error)=e["error"].as_str(){self.fail(error);return Ok(());}
            if !truthy(&value){return Ok(());}
            self.preview=Some((value.clone(),f.at));
            if !truthy(&self.uploaded){self.uploaded=value.clone();self.image(value,Value::Null);}
            self.timer=Some(self.now+350);
        } else {
            if self.hardened && (self.closed || f.generation!=self.generation){return Ok(());}
            if let Some(error)=e["error"].as_str(){self.fail(error);return Ok(());}
            if self.closed || f.generation!=self.generation{return Ok(());}
            self.image(value,f.text);self.request();
        }
        Ok(())
    }
    fn start_action(&mut self,call:&Value)->Option<usize> {
        if call["name"]!="desktop" {self.fail("Unknown tool");return None;}
        let args:Value=match serde_json::from_str(text(&call["arguments"])) {Ok(v)=>v,Err(_)=>{self.fail("Invalid tool arguments");return None;}};
        if let Err(e)=commands::validate(&args["steps"]) {self.fail(e);return None;}
        if self.hardened && self.actions.len()>=32{self.fail("Too many pending actions");return None;}
        let i=self.next_action;self.next_action+=1;self.actions.insert(i,Action{generation:self.generation,call:call["call_id"].clone(),finished:false});
        self.emit("act",json!({"id":i,"steps":args["steps"]}));Some(i)
    }
    fn continue_calls(&mut self) {
        let Some(mut c)=self.continuation.take() else {return;};
        if self.closed || c.generation!=self.generation{return;}
        if let Some(i)=c.waiting {if !self.actions[&i].finished{self.continuation=Some(c);return;}}
        while let Some(call)=c.calls.pop_front() {
            let i=if call["call_id"]==self.started && self.started_idx.is_some(){self.started_idx}else{self.start_action(&call)};
            let Some(i)=i else {return;};
            if !self.actions[&i].finished{c.waiting=Some(i);self.continuation=Some(c);return;}
        }
        self.capture(false,Value::Null);
    }
    fn action(&mut self,e:&Value)->Result<(),String> {
        let i=e["id"].as_u64().ok_or("Invalid action id")? as usize;
        let Some(a)=self.actions.get_mut(&i) else {return if self.hardened && i<self.next_action{Ok(())}else{Err("Unknown action id".into())};};
        if a.finished{return if self.hardened{Ok(())}else{Err("Duplicate action completion".into())};}
        a.finished=true;let g=a.generation;let call=a.call.clone();
        if !self.closed && g==self.generation {
            if let Some(error)=e["error"].as_str(){self.fail(error);}
            else {let output=if truthy(&e["value"]){e["value"].clone()}else{json!("Executed")};self.send(json!({"type":"conversation.item.create","item":{"type":"function_call_output","call_id":call,"output":output}}));}
        }
        self.continue_calls();Ok(())
    }
    fn message(&mut self,e:&Value) {
        if self.closed{return;}
        let r=&e["response"];let turn=self.generation.to_string();let current=r["metadata"]["turn"].as_str()==Some(turn.as_str());
        match text(&e["type"]) {
            "error"=>{if e["error"]["code"]!="response_cancel_not_active" {self.fail(text(&e["error"]["message"]));}},
            "input_audio_buffer.speech_started"=>{self.interrupt();self.emit("status",json!("Listening…"));self.speaking=Some(self.generation);self.capture(true,Value::Null);},
            "input_audio_buffer.committed"=>{
                if self.speaking!=Some(self.generation){return;}
                self.rounds=Some(0);
                if let Some((frame,at))=self.preview.clone().filter(|(_,at)|self.now.saturating_sub(*at)<500){
                    let _=at;
                    if frame!=self.uploaded{self.image(frame,Value::Null);}
                    self.stop_preview();self.emit("arm",Value::Null);self.request();
                }else{self.stop_preview();self.capture(false,Value::Null);}
            },
            "response.created"=>{if current{self.id=r["id"].clone();}},
            "response.output_text.delta"=>{if self.pending && self.id==e["response_id"]{self.reply.push_str(text(&e["delta"]));self.emit("status",json!(self.reply));}},
            "response.output_item.done"=>{
                let call=&e["item"];
                if self.pending && truthy(&self.id) && self.id==e["response_id"] && self.started.is_null() && call["type"]=="function_call" && call["status"]=="completed" && truthy(&call["call_id"]) && self.rounds.unwrap_or(0)<20 {
                    self.started=call["call_id"].clone();self.started_idx=self.start_action(call);
                }
            },
            "response.done"=>{
                if !current || !self.pending{return;}
                self.pending=false;
                if r["status"]!="completed"{self.fail(r["status_details"]["error"]["message"].as_str().filter(|s|!s.is_empty()).unwrap_or("Response interrupted."));return;}
                let calls:VecDeque<Value>=r["output"].as_array().into_iter().flatten().filter(|i|i["type"]=="function_call").cloned().collect();
                if calls.is_empty(){let reply=if self.reply.is_empty(){"Done".into()}else{self.reply.clone()};self.emit("done",json!(reply));return;}
                let rounds=self.rounds.unwrap_or(0)+1;self.rounds=Some(rounds);
                if rounds>20{self.fail("Paused after 20 steps. Ask to continue.");return;}
                self.continuation=Some(Continuation{generation:self.generation,calls,waiting:None});self.continue_calls();
            },
            _=>{},
        }
    }
    fn open(&mut self) {
        self.opened=true;
        let tool:Value=serde_json::from_str(include_str!("../fixtures/desktop-tool.json")).expect("bundled tool schema");
        let mut session=json!({"type":"realtime","output_modalities":["text"],"instructions":format!("{}\nUser preferences: simulation",include_str!("../fixtures/instructions.txt").trim_end_matches('\n')),"tools":[tool],"audio":{"input":{"format":{"type":"audio/pcm","rate":24000},"turn_detection":{"type":"server_vad","silence_duration_ms":270,"prefix_padding_ms":300,"create_response":false,"interrupt_response":false}}}});
        if matches!(self.model.as_str(),"gpt-realtime-2.1"|"gpt-realtime-2.1-mini"){session["reasoning"]=json!({"effort":"low"});}
        self.send(json!({"type":"session.update","session":session}));
        for m in std::mem::take(&mut self.queued){self.emit("send",m);}
    }
    fn prune(&mut self){
        if !self.hardened{return;}
        let generation=self.generation;
        if self.closed {self.frames.clear();self.actions.clear();self.continuation=None;self.queued.clear();self.reply.clear();return;}
        self.frames.retain(|_,f|f.generation==generation&&!f.finished);
        if self.continuation.as_ref().is_some_and(|c|c.generation!=generation){self.continuation=None;}
        let waiting=self.continuation.as_ref().and_then(|c|c.waiting);
        let started=self.started_idx;
        self.actions.retain(|id,a|a.generation==generation&&(!a.finished||Some(*id)==waiting||Some(*id)==started));
    }
    fn step(&mut self,e:&Value)->Result<(),String> {
        match text(&e["kind"]) {
            "open"=>self.open(),"ask"=>{self.interrupt();self.rounds=Some(0);self.capture(false,e["text"].clone());},
            "interrupt"=>self.interrupt(),"close"=>self.close(),"socket_error"=>self.fail(text(&e["error"])),"socket_closed"=>self.fail("Disconnected. Try again."),
            "audio"=>{let bytes:Vec<u8>=e["bytes"].as_array().into_iter().flatten().map(|x|x.as_u64().unwrap_or(0) as u8).collect();self.send(json!({"type":"input_audio_buffer.append","audio":STANDARD.encode(bytes)}));},
            "message"=>self.message(&e["data"]),"frame"=>self.frame(e)?,"act"=>self.action(e)?,
            "advance"=>{let target=self.now.saturating_add(e["ms"].as_u64().unwrap_or(0));if let Some(timer)=self.timer.filter(|t|*t<=target){self.now=timer;self.timer=None;self.capture(true,Value::Null);}self.now=target;},
            _=>return Err("Unknown simulation event".into()),
        }self.prune();Ok(())
    }
}
/// Historical original behavior, including documented race, for differential tests only.
pub fn trace(q:&Value)->Result<Value,String>{trace_mode(q,false)}
/// Proposed fix, separate from original goldens. Still an offline model, not a live provider.
pub fn trace_hardened(q:&Value)->Result<Value,String>{trace_mode(q,true)}
fn trace_mode(q:&Value,hardened:bool)->Result<Value,String>{
    let mut model=Model::new(q,hardened);let mut trace=vec![model.snapshot()];
    let events=q["events"].as_array().ok_or("Missing events")?;
    if events.len()>10_000{return Err("Too many simulation events".into());}
    for e in events{model.step(e)?;trace.push(model.snapshot());}
    Ok(json!(trace))
}
