use opensky_rust::{audio::Pcm,commands,ocr_mask::Workspace,settings::Settings,speech::{self,Speech},updates};
use serde_json::json;

#[test]
fn pcm_streaming_callback_matches_owned_output(){
    let samples:Vec<f32>=(0..1900).map(|i|((i%101) as f32-50.0)/40.0).collect();
    let mut old=Pcm::new(24000).unwrap();let mut new=Pcm::new(24000).unwrap();
    let expected=old.process(&samples);let mut got=Vec::new();
    for chunk in samples.chunks(113){new.process_with(chunk,|b|got.push(b.to_vec()));}
    assert_eq!(expected,got);
}
#[test]
fn speech_ring_wrap_retains_exact_preroll_and_submitted_audio(){
    let mut speech=Speech::new(24000,false);let mut all=Vec::new();
    for i in 0..80i16{let block=i.to_le_bytes().repeat(480);all.push(block.clone());speech.push(&block).unwrap();}
    for _ in 0..4{let block=1000i16.to_le_bytes().repeat(480);all.push(block.clone());speech.push(&block).unwrap();}
    let mut result=None;
    for _ in 0..18{let block=vec![0;960];all.push(block.clone());for e in speech.push(&block).unwrap(){if let speech::Event::Submit{audio,..}=e{result=Some(audio);}}}
    let expected=speech::wave(&all[70..].concat(),24000).unwrap();assert_eq!(result.as_deref(),Some(expected.as_str()));
}
#[test]
fn ocr_workspace_reuse_matches_every_golden_across_dimensions(){
    let mut workspace=Workspace::default();let cases:Vec<serde_json::Value>=serde_json::from_str(include_str!("../fixtures/ocr-mask-v5.json")).unwrap();
    for c in cases.iter().chain(cases.iter().rev()){
        let mut data:Vec<u8>=serde_json::from_value(c["input"].clone()).unwrap();let expected:Vec<u8>=serde_json::from_value(c["expected"].clone()).unwrap();
        workspace.mask(&mut data,c["width"].as_u64().unwrap() as usize,c["height"].as_u64().unwrap() as usize).unwrap();assert_eq!(data,expected);
    }
}
#[test]
fn settings_reject_unexpected_fields_and_preserve_existing_file_on_validation_error(){
    let dir=tempfile::tempdir().unwrap();let path=dir.path().join("settings.json");let good=Settings::default();good.save(&path).unwrap();assert_eq!(Settings::load(&path).unwrap(),good);
    let mut bad=good.clone();bad.model="remote-cloud".into();assert!(bad.save(&path).is_err());assert_eq!(Settings::load(&path).unwrap(),good);
    let mut updated=good.clone();updated.language="en".into();updated.save(&path).unwrap();assert_eq!(Settings::load(&path).unwrap(),updated);
    std::fs::write(&path,br#"{"provider":"ollama","language":"en","model":"qwen3-vl:2b-instruct","secret":"not-allowed"}"#).unwrap();assert!(Settings::load(&path).is_err());
}
#[test]
fn streaming_sha512_checks_corruption_and_size(){
    let digest="3a81oZNherrMQXNJriBBMRLm+k6JqX6iCp7u5ktV05ohkpkqJ0/BqDa6PCOj/uu9RU1EI2Q86A4qmslPpUyknw==";
    assert_eq!(updates::verify_asset(&b"abc"[..],digest,3),Ok(3));
    assert!(updates::verify_asset(&b"abd"[..],digest,3).is_err());assert!(updates::verify_asset(&b"abc"[..],digest,2).is_err());
}
#[test]
fn normalized_phrases_preserve_language_and_local_precedence(){
    assert_eq!(commands::local("scroll down","auto","linux"),Some(json!({"action":"scroll","dy":600})));
    assert_eq!(commands::local("type Keep CASE","en","linux"),Some(json!({"action":"type","text":"Keep CASE"})));
}
#[cfg(feature="replay-tools")]
#[test]
fn stale_frame_failure_is_fixed_without_rewriting_original_oracle(){
    use opensky_rust::realtime_sim::{trace,trace_hardened};
    let q=json!({"model":"test","events":[{"kind":"open"},{"kind":"ask","text":"first"},{"kind":"ask","text":"second"},{"kind":"frame","id":0,"error":"old capture failed"},{"kind":"frame","id":1,"value":"frame"}]});
    let old=trace(&q).unwrap();let new=trace_hardened(&q).unwrap();
    assert_eq!(old[4]["state"]["closed"],true);assert_eq!(new[4]["state"]["closed"],false);assert_eq!(new[5]["state"]["pending"],true);
}
#[cfg(feature="replay-tools")]
#[test]
fn repeated_turns_ignore_old_completions_and_keep_ids_monotonic(){
    use opensky_rust::realtime_sim::trace_hardened;
    let mut events=vec![json!({"kind":"open"})];for i in 0..1000 {events.push(json!({"kind":"ask","text":"next"}));if i>0{events.push(json!({"kind":"frame","id":i-1,"error":"old"}));}}
    events.push(json!({"kind":"frame","id":999,"value":"current"}));let q=json!({"model":"test","events":events});let out=trace_hardened(&q).unwrap();assert_eq!(out.as_array().unwrap().last().unwrap()["state"]["pending"],true);
}
#[test]
fn minicpm_rejects_oversized_frame_before_serialization(){
    use opensky_rust::minicpm::{Session,Effect,MAX_PAYLOAD,BLOCK,BLOCKS};
    let mut s=Session::default();s.receive(r#"{"type":"session.created","mode":"full_duplex"}"#);
    for _ in 0..BLOCKS{s.audio(&vec![0;BLOCK],0);}
    let effects=s.frame(0,Ok(format!("data:image/jpeg;base64,{}","A".repeat(MAX_PAYLOAD))));
    assert!(s.closed());assert!(effects.iter().any(|e|matches!(e,Effect::Error(_))));
}
