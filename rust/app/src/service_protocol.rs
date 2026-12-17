//! Local-only service request/response policies, separated from HTTP I/O.
use serde_json::{json,Value};
use crate::{local_services::{endpoint,local_model,studio_id},updates::truthy,i18n::js_space};
use regex::Regex;
use std::sync::OnceLock;
pub fn studio_result(data:&Value,env:&Value,failed:bool)->Result<Value,String>{
    let fail=format!("Load a vision model in MonstarX Studio and check its local API on {}.",endpoint("studio",env)?);
    let entry=&data["data"][0];
    if failed||entry["owned_by"]!="monstarx-studio"||!studio_id(&entry["id"]){return Err(fail);}
    if entry["capabilities"]["vision"]==false{return Err("This Studio model can’t see the screen. For Qwen4, choose 10 GB Memory Saver or turn it off.".into());}
    Ok(entry["id"].clone())
}
pub fn ollama_result(model:&Value,info:&Value,failed:bool)->Result<Value,String>{
    if !local_model(model){return Err("Choose a locally installed Ollama model.".into());}
    if failed{return Err(format!("Start Ollama and install {} before sending a screenshot.",model.as_str().unwrap()));}
    if truthy(&info["remote_host"])||truthy(&info["remote_model"]){return Err("Ollama cloud models are disabled in local mode.".into());}
    if !crate::catalog::has(&info["capabilities"],"vision"){return Err("Choose an installed Ollama model with vision support.".into());}
    Ok(Value::Null)
}
pub fn ready_result(name:&str,health:&Value,env:&Value)->Result<Value,String>{
    if health["status"]!="ok"||(name=="minicpm"&&(health["engine"]!="comni"||health["opensky_local"]!=true)){
        return Err(format!("Start {} on {} first. See the local setup guide.",if name=="minicpm"{"Studio’s loopback-only MiniCPM server"}else{"whisper-server"},endpoint(name,env)?));
    }Ok(Value::Null)
}
pub fn tags(data:&Value)->Value {json!(data["models"].as_array().into_iter().flatten().filter(|m|local_model(&m["name"])&&!truthy(&m["remote_host"])&&!truthy(&m["remote_model"])).map(|m|m["name"].clone()).collect::<Vec<_>>())}
pub fn vocabulary(token:&str)->Option<&'static str>{match token{"ar"=>Some("الحاسوب، الآلة الحاسبة، المتصفح، البريد، الإعدادات، التقويم."),"hi"=>Some("डेस्कटॉप, कैलकुलेटर, ब्राउज़र, ईमेल, सेटिंग्स, कैलेंडर।"),"ja"=>Some("デスクトップ、電卓、ブラウザ、メール、設定、カレンダー。"),"ko"=>Some("데스크톱, 계산기, 브라우저, 메일, 설정, 달력."),_=>None}}
pub fn transcript(text:&Value,language:&str)->Result<Value,String>{
    let token=crate::languages::whisper_language(language).ok_or("Whisper has no speech model for this language. Type a command or choose another connection.")?;
    let text=text.as_str().ok_or("Missing local transcript.")?;
    let trimmed=text.trim_matches(js_space).trim_end_matches(['.','!','?','。']).trim_matches(js_space);
    static NOISE:OnceLock<Regex>=OnceLock::new();
    if vocabulary(token).is_some_and(|h|h.trim_end_matches(['.','。'])==trimmed)||NOISE.get_or_init(||Regex::new(r"(?i)^(?:\[[^\r\n\u{2028}\u{2029}]*\]|\([^\r\n\u{2028}\u{2029}]*\)|♪[^\r\n\u{2028}\u{2029}]*|you|thank you|thanks for watching)$").unwrap()).is_match(trimmed){return Ok(json!(""));}
    Ok(json!(trimmed))
}
