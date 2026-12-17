use serde_json::Value;
use std::sync::OnceLock;
fn catalog() -> &'static Value {
    static DATA: OnceLock<Value> = OnceLock::new();
    DATA.get_or_init(|| serde_json::from_str(include_str!("../fixtures/languages.json")).expect("language data"))
}
pub fn language_catalog() -> &'static Value { catalog() }
pub fn language_code(value: &str) -> &str {
    if catalog().as_array().unwrap().iter().any(|r| r["id"].as_str() == Some(value)) { value } else { "auto" }
}
pub fn whisper_language(value: &str) -> Option<&str> {
    let id = language_code(value);
    if id == "auto" { return Some("auto"); }
    if !catalog().as_array().unwrap().iter().any(|r| r["id"].as_str() == Some(id) && r["whisper"] == true) {return None;}
    Some(match id.split('-').next().unwrap_or(id) { "fil" => "tl", "jv" => "jw", "nb" => "no", s => s })
}
pub fn language_instructions(value: &str) -> String {
    let id = language_code(value);
    let rule = if id == "auto" { "Reply in the language of the latest spoken or typed request, regardless of the screen language.".to_owned() } else {
        let name = catalog().as_array().unwrap().iter().find(|r| r["id"] == id).and_then(|r| r["label"].as_str()).unwrap_or(id);
        format!("Expect spoken and typed requests in {name} and reply in {name}.")
    };
    rule + " Honor explicit language requests. Preserve literal text, names and UI labels. Keep tool names, parameters, app IDs and shortcut keys unchanged."
}
