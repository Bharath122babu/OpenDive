//! One dispatcher shared by the tests and inert JSONL CLI. Never executes an action.
use crate::{audio,commands,gateway,gemini_wire::Wire,guard, languages,linux,local_services,pointing,providers,speech,updates,visibility};
use serde_json::{json,Value};
fn s(v:&Value)->&str{v.as_str().unwrap_or("")}
fn point(v:&Value)->guard::Point{guard::Point{x:v["x"].as_f64().unwrap_or(0.0),y:v["y"].as_f64().unwrap_or(0.0)}}
fn bytes(v:&Value)->Vec<u8>{v.as_array().into_iter().flatten().map(|b|b.as_u64().unwrap_or(0) as u8).collect()}
fn mode(v:&Value,platform:&str)->guard::Mode{guard::Mode::parse(s(v),platform)}
fn answer<T:serde::Serialize,E:std::fmt::Display>(r:Result<T,E>)->Value{match r{Ok(v)=>json!({"ok":v}),Err(e)=>json!({"error":e.to_string()})}}
pub fn dispatch(q:&Value)->Value{
    if q["op"]=="realtime_hardened" {return answer(crate::realtime_sim::trace_hardened(q));}
    if q["op"]=="realtime_sim" {return answer(crate::realtime_sim::trace(q));}
    if let Some(v)=v3(q){return v;}
    let ok=match s(&q["op"]){
        "local"=>json!(commands::local(s(&q["input"]),q["language"].as_str().unwrap_or("auto"),q["platform"].as_str().unwrap_or("linux"))),
        "validate"=>return answer(commands::validate(&q["steps"]).map(|_|q["steps"].clone())),
        "gateway"=>return answer(gateway::normalize_base_url(s(&q["input"]))),
        "language_code"=>json!(languages::language_code(s(&q["input"]))),"whisper_language"=>json!(languages::whisper_language(s(&q["input"]))),"language_instructions"=>json!(languages::language_instructions(s(&q["input"]))),"language_catalog"=>languages::language_catalog().clone(),
        "endpoint"=>return answer(local_services::endpoint(s(&q["name"]),&q["env"])),"local_model"=>json!(local_services::local_model(&q["input"])),"studio_id"=>json!(local_services::studio_id(&q["input"])),
        "chord"=>return answer(linux::chord(s(&q["input"]))),
        "match_label"=>pointing::match_label(&q["words"],s(&q["target"]),q["width"].as_f64().unwrap_or(0.0),q["height"].as_f64().unwrap_or(0.0)),
        "wave"=>return answer(speech::wave(&bytes(&q["bytes"]),q["rate"].as_u64().unwrap_or(24000) as u32)),"is_loud"=>return answer(speech::is_loud(&bytes(&q["bytes"]))),
        "find_update"=>return answer(updates::find_update(&q["releases"],s(&q["current"]),s(&q["platform"]),s(&q["arch"]))),"verify_manifest"=>return answer(updates::verify_manifest(&q["info"],&q["target"])),
        "available_key"=>providers::available_key(&q["config"],&q["env"]),"model_settings"=>providers::model_settings(&q["config"],&q["env"]),"credentials"=>providers::credentials(&q["config"],&q["env"]),"codex_models"=>providers::codex_models(&q["data"]),
        "pointer_mode"=>json!(match mode(&q["mode"],s(&q["platform"])){guard::Mode::Sensitive=>"sensitive",guard::Mode::Standard=>"standard",guard::Mode::Controller=>"controller"}),
        "moved"=>json!(guard::moved_during_action(mode(&q["mode"],"linux"),point(&q["expected"]),point(&q["current"]))),
        "watch"=>{let mut watch=guard::WatchMovement::new(mode(&q["mode"],"linux"));json!(q["samples"].as_array().into_iter().flatten().map(|x|watch.sample(point(x),x["now"].as_f64().unwrap_or(0.0))).collect::<Vec<_>>())},
        "windows_typing"=>json!(guard::windows_typing(|key|if q["held"].as_array().is_some_and(|a|a.iter().any(|v|v.as_u64()==Some(key as u64))){-32768}else{0})),
        "align"=>{let mut moves=Vec::new();let target=point(&q["target"]);let mut observed=q["observed"].as_array().into_iter().flatten();let result=guard::align_windows_pointer(target,point(&q["current"]),||observed.next().map(point).unwrap_or(target),|p|moves.push(json!({"x":p.x*2.0,"y":p.y*2.0})),q["mode"].as_str().map(|m|guard::Mode::parse(m,"linux")));json!({"moves":moves,"error":result.err()})},
        "visibility"=>{let mut vis=visibility::Visibility::default();let mut visible=updates::truthy(&q["visible"]);let mut focused=updates::truthy(&q["focused"]);let mut destroyed=false;let mut events=Vec::new();let b=&q["bounds"];let bounds=visibility::Bounds{x:point(b).x,y:point(b).y,width:b["width"].as_f64().unwrap_or(0.0),height:b["height"].as_f64().unwrap_or(0.0)};for action in q["actions"].as_array().into_iter().flatten(){match s(&action["kind"]){"park"=>{let parked=vis.park(visible,focused,bounds,action.get("point").filter(|p|!p.is_null()).map(point));if parked{visible=false;events.push(json!("hide"));}events.push(json!(parked));},"restore"=>{if vis.restore(destroyed,visible){visible=true;events.push(json!("showInactive"));}},"visible"=>visible=updates::truthy(&action["value"]),"focused"=>focused=updates::truthy(&action["value"]),"destroyed"=>destroyed=updates::truthy(&action["value"]),_=>{}}}json!({"events":events,"visible":visible})},
        "context"=>{let mut context=commands::LocalCommands::default();let mut results=Vec::new();for a in q["actions"].as_array().into_iter().flatten(){let now=a["now"].as_u64().unwrap_or(0);match s(&a["kind"]){"match"=>results.push(json!(context.parse(s(&a["input"]),s(&a["language"]),"linux",now))),"completed"=>context.completed(&a["step"],now),"reset"=>context.reset(),_=>{}}}json!(results)},
        "pcm"=>{let Some(mut pcm)=audio::Pcm::new(q["rate"].as_u64().unwrap_or(24000) as usize)else{return json!({"error":"Invalid rate"});};let mut blocks=Vec::new();for block in q["blocks"].as_array().into_iter().flatten(){let samples:Vec<f32>=block.as_array().into_iter().flatten().map(|v|v.as_f64().unwrap_or(0.0) as f32).collect();blocks.extend(pcm.process(&samples));}json!(blocks)},
        "speech"=>{let rate=q["rate"].as_u64().unwrap_or(24000) as u32;let mut sp=speech::Speech::new(rate,updates::truthy(&q["local"]));let mut events=Vec::new();for spec in q["blocks"].as_array().into_iter().flatten(){let sample=spec["sample"].as_i64().unwrap_or(0) as i16;let block:Vec<u8>=(0..rate/50).flat_map(|_|sample.to_le_bytes()).collect();for _ in 0..spec["count"].as_u64().unwrap_or(0){let ev=match sp.push(&block){Ok(v)=>v,Err(e)=>return json!({"error":e})};for e in ev{events.push(match e{speech::Event::Start=>json!({"event":"start"}),speech::Event::Prepare=>json!({"event":"prepare"}),speech::Event::Recognize{token,audio}=>json!({"event":"recognize","token":token,"length":audio.len()}),speech::Event::Cancel{token}=>json!({"event":"cancel","token":token}),speech::Event::Submit{audio,pending}=>json!({"event":"submit","length":audio.len(),"pending":pending})});}}}json!(events)},
        "wire"=>{let wire=if q["provider"]=="google"{Wire::Google}else{Wire::Router};let method=s(&q["method"]);let data=s(&q["data"]);match method{"connection"=>wire.connection(s(&q["key"]),s(&q["model"])),"setup"=>wire.setup(s(&q["model"]),s(&q["preferences"]),&q["handle"],"linux"),"audio"=>wire.audio(data),"image"=>wire.image(data),"text"=>wire.text(s(&q["text"]),data),"read"=>return answer(wire.read(&q["message"])),"results"=>{let mut calls=q["calls"].as_array().cloned().unwrap_or_default();match wire.results(&mut calls,data,updates::truthy(&q["finished"])){Ok(v)=>json!({"messages":v,"calls":calls}),Err(e)=>return json!({"error":e})}},_=>return json!({"error":"Unknown method"})}},
        _=>return json!({"error":"Unknown operation"}),
    };json!({"ok":ok})
}

// This mock belongs only to the inert oracle harness. It is not encryption.
struct MockStorage { available:bool, backend:String, events:std::cell::RefCell<Vec<Value>> }
impl providers::SecretStorage for MockStorage {
    fn encryption_available(&self)->bool {self.events.borrow_mut().push(json!("available"));self.available}
    fn backend(&self)->Option<&str> {self.events.borrow_mut().push(json!("backend"));Some(&self.backend)}
    fn encrypt(&mut self,plaintext:&str)->Result<Vec<u8>,String>{self.events.borrow_mut().push(json!("encrypt"));Ok(format!("mock:{plaintext}").into_bytes())}
    fn decrypt(&mut self,ciphertext:&[u8])->Result<String,String>{self.events.borrow_mut().push(json!("decrypt"));String::from_utf8_lossy(ciphertext).strip_prefix("mock:").map(str::to_owned).ok_or_else(||"Invalid mock ciphertext".into())}
}
fn v3(q:&Value)->Option<Value> {
    use crate::{catalog,chat_protocol,i18n,overlay,service_protocol};
    let result=match s(&q["op"]) {
        "ui_language"=>json!(i18n::language(&q["locale"])),
        "translate"=>i18n::translate(s(&q["locale"]),&q["text"],&q["values"]),
        "label_layout"=>overlay::label_layout(&q["step"],&q["viewport"],&q["size"]),
        "mark_label_layout"=>overlay::mark_label_layout(&q["bounds"],&q["viewport"]),
        "router_models"=>return Some(answer(catalog::router_models(&q["data"]))),
        "gateway_models"=>return Some(answer(catalog::gateway_models(&q["data"]))),
        "router_options"=>catalog::router_options(s(&q["model"])),
        "save_config"|"read_key"=>{
            let mut store=MockStorage{available:q["storage"]["available"].as_bool().unwrap_or(true),backend:q["storage"]["backend"].as_str().unwrap_or("mock").to_owned(),events:Default::default()};
            let r=if q["op"]=="save_config"{providers::save_config(&q["config"],&q["prefs"],&mut store,&q["env"])}else{providers::read_key(s(&q["id"]),&q["config"],&mut store,&q["env"])};
            match r{Ok(result)=>json!({"result":result,"events":store.events.into_inner()}),Err(error)=>json!({"error":error,"events":store.events.into_inner()})}
        },
        "studio_result"=>return Some(answer(service_protocol::studio_result(&q["data"],&q["env"],updates::truthy(&q["failed"])))),
        "ollama_result"=>return Some(answer(service_protocol::ollama_result(&q["model"],&q["data"],updates::truthy(&q["failed"])))),
        "ready_result"=>return Some(answer(service_protocol::ready_result(s(&q["name"]),&q["data"],&q["env"]))),
        "tags"=>service_protocol::tags(&q["data"]),
        "transcript"=>return Some(answer(service_protocol::transcript(&q["text"],s(&q["language"])))),
        "chat_trace"=>chat_protocol::trace(q),
        "permissions"=>crate::permissions::permissions(q),
        "microphone"=>crate::permissions::microphone(q),
        "vision_marker"=>return Some(answer(crate::local_vision::marker(s(&q["content"]),s(&q["text"])))),
        "vision_complete"=>crate::local_vision::complete(q),
        _=>return None,
    };Some(json!({"ok":result}))
}
