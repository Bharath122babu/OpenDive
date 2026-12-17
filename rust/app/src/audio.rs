/// AudioWorklet-equivalent packing for a caller that owns the audio stream.
pub struct Pcm {chunk:Vec<u8>,offset:usize}
impl Pcm{
    pub fn new(rate:usize)->Option<Self>{let size=rate/50;if size==0{return None;}Some(Self{chunk:vec![0;size.checked_mul(2)?],offset:0})}
    /// Borrowed PCM blocks are valid only during the callback; no allocation per block.
    pub fn process_with(&mut self,samples:&[f32],mut block:impl FnMut(&[u8])){
        for &sample in samples {
            let v=if sample.is_nan(){0}else{(sample.clamp(-1.0,1.0) as f64*32767.0) as i16};
            self.chunk[self.offset..self.offset+2].copy_from_slice(&v.to_le_bytes());
            self.offset+=2;
            if self.offset==self.chunk.len(){block(&self.chunk);self.offset=0;}
        }
    }
    pub fn process(&mut self,samples:&[f32])->Vec<Vec<u8>>{
        let mut chunks=Vec::new();self.process_with(samples,|block|chunks.push(block.to_vec()));chunks
    }
}
