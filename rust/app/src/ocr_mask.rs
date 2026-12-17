//! Exact BGRA preprocessing algorithm from app/label-worker.js (mask).
//! OCR recognition/worker timeout is a separate boundary, not implemented here.
#[derive(Default)]
pub struct Workspace { sum: Vec<u32>, gray: Vec<u8> }
impl Workspace {
pub fn mask(&mut self, data:&mut [u8], width:usize, height:usize)->Result<(),String>{
    let count=width.checked_mul(height).filter(|n|*n>0&&*n<=4_000_000).ok_or("Invalid image dimensions")?;
    if data.len()!=count*4{return Err("Invalid bitmap length".into());}
    let stride=width+1;
    self.sum.resize(stride*(height+1),0);
    self.gray.resize(count,0);
    // The first row and column are the zero border of the integral image.
    self.sum[..stride].fill(0);
    for y in 1..=height { self.sum[y*stride]=0; }
    let sum=&mut self.sum;
    let gray=&mut self.gray;
    for y in 0..height {
        let mut row=0u32;
        for x in 0..width {
            let i=y*width+x;let k=i*4;
            gray[i]=((data[k] as u32+6*data[k+1] as u32+3*data[k+2] as u32)/10) as u8;
            row+=gray[i] as u32;sum[(y+1)*stride+x+1]=sum[y*stride+x+1]+row;
        }
    }
    for y in 0..height {
        let a=y.saturating_sub(16)*stride;let b=(y+16).min(height)*stride;
        for x in 0..width {
            let left=x.saturating_sub(16);let right=(x+16).min(width);
            // Widen before subtraction: JavaScript subtraction is signed Number arithmetic.
            let total=sum[b+right] as i64-sum[b+left] as i64-sum[a+right] as i64+sum[a+left] as i64;
            let mean=total as f64/((right-left)*(b/stride-a/stride)) as f64;
            let i=y*width+x;let value=gray[i] as f64;
            data[i*4..i*4+3].fill(if value>194.0&&value>mean+33.0&&mean<165.0{0}else{255});
        }
    }Ok(())
}
}
/// Compatibility entry point; repeated callers should retain a Workspace.
pub fn mask(data:&mut [u8], width:usize, height:usize)->Result<(),String>{
    Workspace::default().mask(data,width,height)
}
