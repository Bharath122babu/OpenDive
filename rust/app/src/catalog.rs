//! Model catalog filtering; localeCompare parity is scoped to normal ASCII model IDs.
use serde_json::{json,Value};
use std::cmp::Ordering;
pub(crate) fn has(v:&Value, needle:&str)->bool { v.as_array().is_some_and(|a| a.iter().any(|v| v==needle)) || v.as_str().is_some_and(|s| s.contains(needle)) }
fn compare(a:&str,b:&str)->Ordering {
    // English ICU order for common model-ID punctuation, followed by numeric and letter weights.
    fn weight(c:char)->(u8,u32) { match c { '_' => (0,0), '-' => (0,1), ':' => (0,2), '.' => (0,3), '@' => (0,4), '/' => (0,5), '+' => (0,6), '0'..='9' => (1,c as u32), _ => (2,c.to_ascii_lowercase() as u32) } }
    a.chars().map(weight).cmp(b.chars().map(weight)).then_with(|| a.chars().map(|c| c.is_ascii_uppercase()).cmp(b.chars().map(|c| c.is_ascii_uppercase())))
}
pub fn router_models(data:&Value)->Result<Value,String> {
    let mut result=Vec::new();
    for m in data.as_array().ok_or("data.filter is not a function")? {
        let modalities=&m["architecture"]["input_modalities"];
        if !has(modalities,"image") || !has(&m["supported_parameters"],"tools") { continue; }
        let id=m["id"].as_str().ok_or("Invalid model ID")?;
        if !id.ends_with(":batch") { result.push(json!({"id":id,"audio":has(modalities,"audio")})); }
    }
    result.sort_by(|a,b| b["audio"].as_bool().cmp(&a["audio"].as_bool()).then_with(||compare(a["id"].as_str().unwrap(),b["id"].as_str().unwrap())));
    Ok(json!(result))
}
pub fn gateway_models(data:&Value)->Result<Value,String> {
    let mut result=Vec::new();
    for m in data.as_array().ok_or("data.filter is not a function")? {
        if m["type"]!="language" || !has(&m["modalities"]["input"],"image") || !has(&m["modalities"]["output"],"text") {continue;}
        let tools=if m["supported_parameters"].is_null(){has(&m["tags"],"tool-use")}else{has(&m["supported_parameters"],"tools")};
        if !tools {continue;}
        let id=m["id"].as_str().ok_or("Invalid model ID")?;
        if !["-batch",":batch","/batch"].iter().any(|s|id.ends_with(*s)) {result.push(json!({"id":id}));}
    }
    result.sort_by(|a,b|compare(a["id"].as_str().unwrap(),b["id"].as_str().unwrap()));
    Ok(json!(result))
}
pub fn router_options(model:&str)->Value { if ["google/gemini-3.5-flash","google/gemini-4-neon"].contains(&model) {json!({"reasoning":{"effort":"low"}})} else {json!({})} }
