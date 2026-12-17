use serde_json::Value;
use regex::Regex;
use std::sync::OnceLock;
fn matches(cache: &'static OnceLock<Regex>, pattern: &str, input: &str) -> bool {
    cache.get_or_init(|| Regex::new(pattern).expect("constant regex")).is_match(input)
}
pub fn endpoint(name: &str, env: &Value) -> Result<String,String> {
    let default = match name { "studio"=>"8080", "whisper"=>"8178", "minicpm"=>"9060", "ollama"=>"11434", _=>return Err("Unknown local service.".into()) };
    let key=format!("OPENSKY_{}_PORT", name.to_uppercase());
    let port=env[&key].as_str().filter(|s| !s.is_empty()).unwrap_or(default);
    static PORT:OnceLock<Regex>=OnceLock::new();
    if !matches(&PORT,r"^[1-9][0-9]{0,4}$",port) || port.parse::<u32>().unwrap_or(65536)>65535 {return Err(format!("Invalid local port for {name}."));}
    Ok(format!("http://127.0.0.1:{port}"))
}
pub fn local_model(model: &Value) -> bool {
    static ID:OnceLock<Regex>=OnceLock::new(); static CLOUD:OnceLock<Regex>=OnceLock::new();
    model.as_str().is_some_and(|m| matches(&ID,r"^[A-Za-z0-9_][A-Za-z0-9_.:/-]{0,159}$",m) && !matches(&CLOUD,r"(?i)(?:^|[-:/.])cloud(?:$|[:/.-])",m))
}
pub fn studio_id(model: &Value) -> bool {
    static ID:OnceLock<Regex>=OnceLock::new();
    model.as_str().is_some_and(|m| matches(&ID,r"^[\p{L}\p{N}][\p{L}\p{N} ._+:()/-]{0,159}$",m))
}
