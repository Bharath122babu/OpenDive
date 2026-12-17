//! Synthetic CPU microbenchmarks only, not provider or native desktop latency.
use opensky_rust::{commands,ocr_mask::Workspace,audio::Pcm};
use std::{hint::black_box,time::Instant};
fn measure(name:&str,n:usize,mut f:impl FnMut()){
    for _ in 0..5 {f();}let mut times=Vec::with_capacity(n);for _ in 0..n {let t=Instant::now();f();times.push(t.elapsed().as_nanos());}times.sort_unstable();
    let p=|k:usize| times[((n*k+99)/100).saturating_sub(1)];println!("{name}: n={n}, p50={} ns, p95={} ns, p99={} ns",p(50),p(95),p(99));
}
fn main(){
    measure("command",10000,||{black_box(commands::local(black_box("scroll down"),"auto","linux"));});
    let mut image=vec![200;1920*1080*4];let mut workspace=Workspace::default();measure("1080p reused OCR workspace",50,||{image.fill(200);workspace.mask(&mut image,1920,1080).unwrap();black_box(&image);});
    let mut pcm=Pcm::new(24000).unwrap();let samples=vec![0.1;24000];measure("1s PCM callback",100,||{pcm.process_with(&samples,|b|{black_box(b);});});
}
