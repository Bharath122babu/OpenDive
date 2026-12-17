//! Pure localization from app/i18n.js: DOM walking is a separate host concern.
use regex::Regex;
use serde_json::Value;
use std::sync::OnceLock;
pub fn language(locale: &Value) -> &'static str {
    static RE: OnceLock<Regex> = OnceLock::new();
    if RE.get_or_init(|| Regex::new(r"(?i)^ko(?:[-_]|$)").unwrap()).is_match(&js_string(locale)) { "ko" } else { "en" }
}
pub(crate) fn js_string(v: &Value) -> String {
    match v {
        Value::String(s) => s.clone(),
        Value::Null => "null".into(),
        Value::Array(a) => a.iter().map(|v| if v.is_null() { String::new() } else { js_string(v) }).collect::<Vec<_>>().join(","),
        Value::Object(_) => "[object Object]".into(),
        Value::Number(n) => {
            if let Some(x) = n.as_f64() { if x == 0.0 { return "0".into(); } if x.fract() == 0.0 && x.abs() < 1e21 { return format!("{x:.0}"); } }
            n.to_string()
        },
        Value::Bool(b) => b.to_string(),
    }
}
pub(crate) fn js_space(c: char) -> bool { matches!(c, '\u{0009}'..='\u{000d}' | ' ' | '\u{00a0}' | '\u{1680}' | '\u{2000}'..='\u{200a}' | '\u{2028}' | '\u{2029}' | '\u{202f}' | '\u{205f}' | '\u{3000}' | '\u{feff}') }
pub fn translate(locale: &str, text: &Value, values: &Value) -> Value {
    static DICT: OnceLock<Value> = OnceLock::new();
    static TOKEN: OnceLock<Regex> = OnceLock::new();
    let Some(text) = text.as_str() else { return text.clone(); };
    let dict = DICT.get_or_init(|| serde_json::from_str(include_str!("../fixtures/korean.json")).unwrap());
    let message = if locale == "ko" { dict[text].as_str().unwrap_or(text) } else { text };
    Value::String(TOKEN.get_or_init(|| Regex::new(r"\{([a-z]+)\}").unwrap()).replace_all(message, |c: &regex::Captures<'_>| {
        values.get(&c[1]).map(js_string).unwrap_or_else(|| c[0].to_owned())
    }).into_owned())
}
