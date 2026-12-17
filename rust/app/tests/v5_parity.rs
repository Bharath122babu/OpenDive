use opensky_rust::{minicpm::{Effect,Session},ocr_mask};
use serde_json::{json,Value};
fn normal(e:Effect)->Value{
    let (kind,value)=match e {
        Effect::Send(v)=>("send",v),Effect::Capture{id,background}=>("capture",json!({"id":id,"background":background})),
        Effect::Ready=>("ready",Value::Null),Effect::Cancel=>("cancel",Value::Null),Effect::Close=>("close",Value::Null),
        Effect::Done(s)=>("done",json!(s)),Effect::Error(s)=>("error",json!(s)),
    };json!({"kind":kind,"value":value})
}
#[test]
fn original_minicpm_session_replay(){
    let cases:Vec<Value>=serde_json::from_str(include_str!("../fixtures/minicpm-v5.json")).unwrap();
    for case in cases {let mut s=Session::default();let mut steps=vec![];
        for e in case["events"].as_array().unwrap(){let out=match e["kind"].as_str().unwrap(){
            "open"=>s.open(),"message"=>s.receive(&e["data"].to_string()),"raw"=>s.receive(e["data"].as_str().unwrap()),
            "ask"=>s.ask(),"interrupt"=>s.interrupt(),"close"=>s.close(),"timeout"=>s.timeout(),"socket_error"=>s.socket_error(),"socket_closed"=>s.socket_closed(),
            "audio"=>{let sample=e["sample"].as_i64().unwrap_or(0) as i16;let b=if let Some(n)=e["size"].as_u64(){vec![0;n as usize]}else{sample.to_le_bytes().repeat(320)};let mut out=vec![];for _ in 0..e["count"].as_u64().unwrap(){out.extend(s.audio(&b,e["buffered"].as_u64().unwrap_or(0) as usize));}out},
            "frame"=>s.frame(e["id"].as_u64().unwrap(),if let Some(error)=e["error"].as_str(){Err(error.into())}else{Ok(e["value"].as_str().unwrap().into())}),
            other=>panic!("Unknown event {other}"),
        };steps.push(out.into_iter().map(normal).collect::<Vec<_>>());}
        let actual=json!(steps);
        for (i,(a,b)) in actual.as_array().unwrap().iter().zip(case["expected"].as_array().unwrap()).enumerate(){assert!(a==b,"{} event {i} differs",case["name"]);}
        assert_eq!(actual.as_array().unwrap().len(),case["expected"].as_array().unwrap().len());
    }
}
#[test]
fn original_ocr_mask_pixel_replay(){
    let cases:Vec<Value>=serde_json::from_str(include_str!("../fixtures/ocr-mask-v5.json")).unwrap();
    for (i,c) in cases.iter().enumerate(){let mut data:Vec<u8>=serde_json::from_value(c["input"].clone()).unwrap();let expected:Vec<u8>=serde_json::from_value(c["expected"].clone()).unwrap();ocr_mask::mask(&mut data,c["width"].as_u64().unwrap() as usize,c["height"].as_u64().unwrap() as usize).unwrap();assert!(data==expected,"OCR case {i} differs");}
    assert!(ocr_mask::mask(&mut [],0,1).is_err());assert!(ocr_mask::mask(&mut [0;3],1,1).is_err());
}
