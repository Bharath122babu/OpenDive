//! Local vision request codec, reply decoding and point-only validation.
//! No networking or actions occur here.
use regex::Regex;
use serde_json::{json,Value};
use crate::{commands,local_services::endpoint,i18n::js_space,updates::truthy};
use std::sync::OnceLock;
pub fn marker(content:&str,text:&str)->Result<Value,String>{
    static RE:OnceLock<Regex>=OnceLock::new();
    let re=RE.get_or_init(||Regex::new(r"^\[\s*(?:\(\s*([0-9]{1,4})\s*,\s*([0-9]{1,4})\s*\)|([0-9]{1,4})\s*,\s*([0-9]{1,4}))\s*\]$").unwrap());
    let c=re.captures(content.trim_matches(js_space)).ok_or("I couldn’t locate that control.")?;
    let get=|a:usize,b:usize|c.get(a).or_else(||c.get(b)).unwrap().as_str().parse::<u32>().unwrap();
    let steps=json!([{"action":"label","text":text,"x":get(1,3),"y":get(2,4)}]);commands::validate(&steps)?;Ok(steps)
}
fn schema()->Value{
    let tool:Value=serde_json::from_str(include_str!("../fixtures/desktop-tool.json")).unwrap();
    let mut steps=tool["parameters"]["properties"]["steps"].clone();steps["minItems"]=json!(0);
    json!({"type":"object","properties":{"answer":{"type":"string","description":"Brief final answer. Empty while acting."},"steps":steps},"required":["answer","steps"],"additionalProperties":false})
}
pub fn complete(q:&Value)->Value{
    let studio=q["provider"]=="studio";let point=truthy(&q["point"]);let mut request=Value::Null;
    let result=(||->Result<Value,String>{
        let url=if studio{format!("{}/v1/chat/completions",endpoint("studio",&q["env"]) ?)}else{format!("{}/api/chat",endpoint("ollama",&q["env"]) ?)};
        let mut body=json!({"model":q["model"],"stream":false,"messages":q["messages"]});
        if studio{body["temperature"]=json!(0);body["max_tokens"]=json!(if point{80}else{384});body["chat_template_kwargs"]=json!({"enable_thinking":false});}else{if !point{body["format"]=schema();}body["think"]=json!(false);body["options"]=json!({"temperature":0,"num_predict":if point{80}else{384}});}
        request=json!({"url":url,"method":"POST","redirect":"error","headers":{"Content-Type":"application/json"},"body":body});
        if let Some(e)=q["response"]["error"].as_str(){return Err(e.into());}
        let status=q["response"]["status"].as_u64().unwrap_or(200);
        if !(200..300).contains(&status){return Err(format!("{} returned {status}. Check your vision model and context length.",if studio{"MonstarX Studio"}else{"Ollama"}));}
        let data=&q["response"]["body"];let message=if studio{&data["choices"][0]["message"]}else{&data["message"]};
        Ok(json!(message["content"].as_str().ok_or("Missing local model response.")?))
    })();
    match result{Ok(result)=>json!({"request":request,"result":result}),Err(error)=>json!({"request":request,"error":error})}
}
