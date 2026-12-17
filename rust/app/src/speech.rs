// PCM16 little-endian, mono. The host owns recording consent and network I/O.
use std::collections::VecDeque;
use base64::{Engine as _,engine::general_purpose::STANDARD};
pub fn wave(data:&[u8],rate:u32)->Result<String,&'static str>{
    wave_parts(data,&[],rate)
}
fn wave_parts(first:&[u8],second:&[u8],rate:u32)->Result<String,&'static str>{
    let total=first.len().checked_add(second.len()).ok_or("PCM too large")?;
    let len=u32::try_from(total).map_err(|_|"PCM too large")?;
    let riff=len.checked_add(36).ok_or("PCM too large")?;
    let byte_rate=rate.checked_mul(2).ok_or("Invalid rate")?;
    let mut out=Vec::with_capacity(44+total);
    out.extend(b"RIFF");out.extend(riff.to_le_bytes());out.extend(b"WAVEfmt ");out.extend(16u32.to_le_bytes());out.extend(1u16.to_le_bytes());out.extend(1u16.to_le_bytes());out.extend(rate.to_le_bytes());out.extend(byte_rate.to_le_bytes());out.extend(2u16.to_le_bytes());out.extend(16u16.to_le_bytes());out.extend(b"data");out.extend(len.to_le_bytes());out.extend(first);out.extend(second);
    Ok(format!("data:audio/wav;base64,{}",STANDARD.encode(out)))
}
pub fn is_loud(data:&[u8])->Result<bool,&'static str>{
    if data.len()%2!=0{return Err("PCM16 requires an even number of bytes");}
    let power:f64=data.chunks_exact(2).map(|b|f64::from(i16::from_le_bytes([b[0],b[1]])).powi(2)).sum();Ok(power>(data.len() as f64/2.0)*380.0f64.powi(2))
}
#[derive(Debug,Clone,PartialEq)]
pub enum Event{Start,Prepare,Recognize{token:u64,audio:String},Cancel{token:u64},Submit{audio:String,pending:Option<u64>}}
/// Deterministic segmentation. A host must execute events in order and transfer
/// a submitted pending token to the turn owner. No request runs in this module.
pub struct Speech{rate:u32,local:bool,parts:VecDeque<u8>,loud:usize,quiet:usize,active:bool,attempts:usize,pending:Option<u64>,next_token:u64}
impl Speech{
    pub fn new(rate:u32,local:bool)->Self{Self{rate,local,parts:VecDeque::new(),loud:0,quiet:0,active:false,attempts:0,pending:None,next_token:0}}
    fn clear(&mut self){self.parts.clear();self.loud=0;self.quiet=0;self.active=false;self.attempts=0;}
    pub fn reset(&mut self)->Vec<Event>{let mut events=Vec::new();if let Some(token)=self.pending.take(){events.push(Event::Cancel{token});}self.clear();events}
    fn clip(&self)->Result<String,&'static str>{let (a,b)=self.parts.as_slices();wave_parts(a,b,self.rate)}
    pub fn push(&mut self,bytes:&[u8])->Result<Vec<Event>,&'static str>{
        let mut events=Vec::new();if self.rate==0||self.rate%25!=0||bytes.len()!=self.rate as usize/25{return Ok(events);}
        let loud=is_loud(bytes)?;self.parts.extend(bytes.iter().copied());let blocks=self.parts.len()/bytes.len();let pause=if self.local{13}else{18};
        if !self.active{if blocks>14{self.parts.drain(..bytes.len());}self.loud=if loud{self.loud+1}else{0};if self.loud>=4{events.push(Event::Start);self.active=true;}return Ok(events);}
        if loud{if let Some(token)=self.pending.take(){events.push(Event::Cancel{token});}}
        self.quiet=if loud{0}else{self.quiet+1};
        if self.quiet==pause-7{events.push(Event::Prepare);if self.local&&blocks<=150&&self.attempts<2{self.attempts+=1;self.next_token+=1;let token=self.next_token;let audio=self.clip()?;self.pending=Some(token);events.push(Event::Recognize{token,audio});}}
        if self.quiet>=pause||blocks>=1500{let pending=self.pending.take();let audio=self.clip()?;self.clear();events.push(Event::Submit{audio,pending});}Ok(events)
    }
}
