//! Port of app/minicpm.js. The session reducer is used by the live transport,
//! not a second simulation implementation. Captions are text, never actions.
use base64::{engine::general_purpose::STANDARD, Engine};
use serde_json::{json, Value};
use std::mem;

pub const RATE: usize = 16_000;
pub const BLOCK: usize = 640;
pub const BLOCKS: usize = 50;
pub const MAX_PAYLOAD: usize = 1024 * 1024;
const BACKLOG: usize = 512 * 1024;
const LAG: &str = "MiniCPM is falling behind. Close other models and try again.";

#[derive(Debug, PartialEq)]
pub enum Effect {
    Send(Value), Capture { id: u64, background: bool }, Done(String),
    Ready, Cancel, Close, Error(String),
}
#[derive(Default)]
pub struct Session {
    connected: bool, closed: bool, samples: Vec<u8>, spare: Vec<u8>, capture: Option<(u64, Vec<u8>)>,
    next_id: u64, missed: u32, emitted: bool, response: Option<Value>, caption: Vec<u16>,
}
impl Session {
    pub fn connected(&self) -> bool { self.connected }
    pub fn closed(&self) -> bool { self.closed }
    pub fn open(&self) -> Vec<Effect> {
        if self.closed {return vec![];}
        vec![Effect::Send(json!({"type":"session.init","payload":{"mode":"full_duplex","use_tts":false}}))]
    }
    pub fn close(&mut self) -> Vec<Effect> {
        if self.closed {return vec![];}
        self.closed=true; self.connected=false; self.samples.clear(); self.spare.clear(); self.capture=None;
        vec![Effect::Close]
    }
    pub fn fail(&mut self, message: &str) -> Vec<Effect> {
        if self.closed {return vec![];}
        let mut out=self.close(); out.push(Effect::Error(message.into())); out
    }
    pub fn timeout(&mut self) -> Vec<Effect> {
        if self.connected {vec![]} else {self.fail("MiniCPM took too long to load.")}
    }
    pub fn socket_error(&mut self) -> Vec<Effect> {self.fail("MiniCPM connection failed. Check the local server.")}
    pub fn socket_closed(&mut self) -> Vec<Effect> {self.fail("MiniCPM disconnected. Start listening again.")}
    pub fn interrupt(&self) -> Vec<Effect> {vec![Effect::Cancel]}
    pub fn ask(&self) -> Vec<Effect> {vec![Effect::Done("Ask MiniCPM by voice. You can still type built-in commands like “scroll down”.".into())]}
    pub fn receive(&mut self, raw: &str) -> Vec<Effect> {
        if self.closed {return vec![];}
        let Ok(event)=serde_json::from_str::<Value>(raw) else {return self.fail("Unexpected MiniCPM reply.");};
        let kind=event["type"].as_str().unwrap_or("");
        if matches!(kind,"session.closed"|"error") {return self.fail("MiniCPM session ended. Check the model files and close any other session.");}
        if !self.connected {
            if kind!="session.created" || event["mode"]!="full_duplex" {return self.fail("This server doesn’t support MiniCPM Live.");}
            self.connected=true; return vec![Effect::Ready];
        }
        if !matches!(kind,"response.output.delta"|"response.done") {return vec![];}
        self.missed=0;
        if event["kind"]=="listen" {self.caption.clear();return vec![];}
        let Some(text)=event["text"].as_str().filter(|s|!s.trim_matches(crate::i18n::js_space).is_empty()) else {return vec![];};
        let response=event.get("response_id").cloned();
        if kind=="response.done" && self.emitted && self.response==response {return vec![];}
        self.emitted=true;self.response=response;
        self.caption.extend(text.encode_utf16());
        if self.caption.len()>3000 {self.caption.drain(..self.caption.len()-3000);}
        vec![Effect::Done(String::from_utf16_lossy(&self.caption).trim_matches(crate::i18n::js_space).to_owned())]
    }
    pub fn audio(&mut self, bytes: &[u8], buffered: usize) -> Vec<Effect> {
        if !self.connected || bytes.len()!=BLOCK {return vec![];}
        self.samples.extend_from_slice(bytes);
        if self.samples.len()!=BLOCK*BLOCKS {return vec![];}
        let samples=mem::replace(&mut self.samples,mem::take(&mut self.spare));
        if self.capture.is_some() || buffered>BACKLOG || self.missed>=10 {return self.fail(LAG);}
        let id=self.next_id;self.next_id+=1;self.capture=Some((id,samples));
        vec![Effect::Capture{id,background:true}]
    }
    pub fn frame(&mut self, id: u64, result: Result<String,String>) -> Vec<Effect> {
        if !self.connected || self.capture.as_ref().map(|(i,_)|*i)!=Some(id) {return vec![];}
        let (_,mut samples)=self.capture.take().unwrap();
        let frame=match result {Ok(v)=>v,Err(e)=>return self.fail(&e)};
        let Some(image)=frame.strip_prefix("data:image/jpeg;base64,") else {return self.fail("MiniCPM needs a screen image.");};
        if image.len()>MAX_PAYLOAD{return self.fail(LAG);}
        let image=image.split(',').next().unwrap_or("");
        // Reserve space for the encoded 1-second audio block and JSON overhead.
        if image.len()>MAX_PAYLOAD-100_000 {return self.fail(LAG);}
        let audio:Vec<u8>=samples.chunks_exact(2).flat_map(|b|(i16::from_le_bytes([b[0],b[1]]) as f32/32768.0).to_le_bytes()).collect();
        samples.clear(); self.spare=samples;
        self.missed+=1;
        vec![Effect::Send(json!({"type":"input.append","input":{"audio":STANDARD.encode(audio),"video_frames":[image],"max_slice_nums":1}}))]
    }
}
