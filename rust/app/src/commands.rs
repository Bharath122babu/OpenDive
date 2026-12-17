use regex::Regex;
use serde_json::{json, Value};
use std::{collections::HashMap, sync::OnceLock};
use unicode_normalization::UnicodeNormalization;

const APPS: &[&str] = &["calendar", "mail", "calculator", "notes", "files", "browser", "settings", "music", "camera", "spotify", "chrome", "slack", "textedit", "notepad", "desktop", "downloads", "documents", "pictures", "videos"];
const FOLDERS: &[&str] = &["desktop", "downloads", "documents", "pictures", "videos"];
const ACTIONS: &[&str] = &["open", "move", "click", "double_click", "right_click", "scroll", "press", "type", "label", "box", "line", "copy_region", "record", "wait"];
// Compile all fixed patterns once. Immutable lookups do not acquire a mutex.
fn re(pattern: &'static str) -> &'static Regex {
    static REGEXES: OnceLock<HashMap<&'static str, Regex>> = OnceLock::new();
    REGEXES.get_or_init(|| [
        r"^(?:hey,? )?open ?sky,? ",
        r"^(?:can you |could you )",
        r"^please,? ",
        r",? please$",
        r"^(?:go|switch) to (?:the )?((?:next|previous|last) tab)$",
        r"^(?:go to |switch to )?tab ([1-9])$",
        r"^press (?:the )?(left|right|up|down) arrow(?: key)?$",
        r"^scroll (up|down)(?: (a (?:little(?: bit)?|bit)(?: more)?|more|again|[0-9]+))?$",
        r"^(?:right|double)[ -]click$",
        r"^(?:take a |copy a )?screenshot$",
        r"(?is)^(type|label) (.+)$",
        r"^open (?:(?:my|the) )?([a-z]+)( folder)?$",
        r"(?i)^press ((?:(?:primary|ctrl|alt|shift|meta)\s*\+\s*){0,4}(?:[a-z0-9,./=\-]|space|enter|tab|escape|backspace|delete|home|end|left|right|up|down|pageup|pagedown))$",
        r"^record ([0-9]+)(?: seconds?)?$",
    ].into_iter().map(|p| (p, Regex::new(p).expect("constant regex"))).collect())
        .get(pattern).expect("registered constant regex")
}
fn data() -> &'static Value {
    static DATA: OnceLock<Value> = OnceLock::new();
    DATA.get_or_init(|| serde_json::from_str(include_str!("../fixtures/shortcuts.json")).expect("bundled data"))
}
fn phrases() -> &'static Value {
    static DATA: OnceLock<Value> = OnceLock::new();
    DATA.get_or_init(|| serde_json::from_str(include_str!("../fixtures/phrases.json")).expect("bundled data"))
}
fn spoken(input: &str) -> String {
    let s = input.trim().to_lowercase();
    let s = s.trim_end_matches(['.', '!', '?']).trim().split_whitespace().collect::<Vec<_>>().join(" ");
    let s = re(r"^(?:hey,? )?open ?sky,? ").replace(&s, "");
    let s = re(r"^(?:can you |could you )").replace(&s, "");
    let s = re(r"^please,? ").replace(&s, "");
    re(r",? please$").replace(&s, "").into_owned()
}
fn normalize(input: &str) -> String {
    let s: String = input.nfc().collect::<String>().to_lowercase().replace('’', "'").chars().filter(|c| !matches!(*c, '\u{0640}' | '\u{064b}'..='\u{0652}')).collect();
    s.split_whitespace().collect::<Vec<_>>().join(" ").trim_end_matches(['。', '.', '!', '！', '?', '？', '؟', '۔', '।', '።']).trim().to_owned()
}
fn press(text: &str) -> Value { json!({"action":"press", "text":text}) }
fn scroll(dy: i64) -> Value { json!({"action":"scroll", "dy":dy}) }
fn number(s: &str) -> i64 { s.parse().unwrap_or(i64::MAX) }
fn shortcut(s: &str, platform: &str) -> Option<Value> {
    if let Some(key) = data()["navigation"][s][if platform == "darwin" {0} else {1}].as_str() { return Some(press(key)); }
    if let Some(key) = data()["keys"][s].as_str() { return Some(press(key)); }
    if let Some(c) = re(r"^(?:go|switch) to (?:the )?((?:next|previous|last) tab)$").captures(s) { return Some(press(data()["keys"][&c[1]].as_str()?)); }
    if let Some(c) = re(r"^(?:go to |switch to )?tab ([1-9])$").captures(s) { return Some(press(&format!("primary+{}", &c[1]))); }
    if let Some(c) = re(r"^press (?:the )?(left|right|up|down) arrow(?: key)?$").captures(s) { return Some(press(&c[1])); }
    if let Some(c) = re(r"^scroll (up|down)(?: (a (?:little(?: bit)?|bit)(?: more)?|more|again|[0-9]+))?$").captures(s) {
        let amount = c.get(2).map(|v| v.as_str()).unwrap_or("");
        let dy = if amount.starts_with("a ") {200} else if matches!(amount, "" | "more" | "again") {600} else {number(amount)};
        return Some(scroll(if &c[1] == "up" {-dy} else {dy}));
    }
    if re(r"^(?:right|double)[ -]click$").is_match(s) { return Some(json!({"action":if s.starts_with("right") {"right_click"} else {"double_click"}})); }
    if re(r"^(?:take a |copy a )?screenshot$").is_match(s) { return Some(json!({"action":"copy_region","x":0,"y":0,"w":1000,"h":1000})); }
    None
}
// Keep the original row and action precedence, including ambiguous phrases.
fn phrase_index() -> &'static HashMap<String, Vec<(&'static str, &'static str)>> {
    static INDEX: OnceLock<HashMap<String, Vec<(&'static str, &'static str)>>> = OnceLock::new();
    INDEX.get_or_init(|| {
        let mut index: HashMap<String, Vec<(&'static str, &'static str)>> = HashMap::new();
        if let Some(rows) = phrases().as_object() {
            for (lang, row) in rows {
                for kind in ["up", "down", "calculator", "browser"] {
                    let value = &row[kind];
                    for phrase in std::iter::once(value).chain(value.as_array().into_iter().flatten()).filter_map(Value::as_str) {
                        index.entry(normalize(phrase)).or_default().push((lang.as_str(), kind));
                    }
                }
            }
        }
        index
    })
}
fn quick(input: &str, language: &str) -> Option<Value> {
    let n = normalize(input);
    let language = crate::languages::language_code(language);
    let code = if phrases().get(language).is_some() { language } else { match language { "zh-Hans" => "zh", "pt-PT" => "pt", other => other } };
    let (_, kind) = phrase_index().get(&n)?.iter().copied().find(|(lang, _)| code == "auto" || *lang == code || *lang == "en")?;
    Some(match kind { "up" => scroll(-600), "down" => scroll(600), _ => json!({"action":"open","text":kind}) })
}
pub fn local(input: &str, language: &str, platform: &str) -> Option<Value> {
    if let Some(c) = re(r"(?is)^(type|label) (.+)$").captures(input.trim()) {
        let a = c[1].to_ascii_lowercase();
        return Some(if a == "label" {json!({"action":a,"text":&c[2],"x":500,"y":400})} else {json!({"action":a,"text":&c[2]})});
    }
    let s = spoken(input);
    if let Some(c) = re(r"^open (?:(?:my|the) )?([a-z]+)( folder)?$").captures(&s) {
        if FOLDERS.contains(&&c[1]) || (c.get(2).is_none() && APPS.contains(&&c[1])) { return Some(json!({"action":"open","text":&c[1]})); }
    }
    if let Some(v) = shortcut(&s, platform) { return Some(v); }
    let key = re(r"(?i)^press ((?:(?:primary|ctrl|alt|shift|meta)\s*\+\s*){0,4}(?:[a-z0-9,./=\-]|space|enter|tab|escape|backspace|delete|home|end|left|right|up|down|pageup|pagedown))$");
    if let Some(c) = key.captures(input.trim()).or_else(|| key.captures(&s)) {return Some(press(&c[1]));}
    if s == "click" {return Some(json!({"action":"click"}));}
    if let Some(c) = re(r"^record ([0-9]+)(?: seconds?)?$").captures(&s) {return Some(json!({"action":"record","seconds":number(&c[1])}));}
    quick(input, language)
}
fn num(v: &Value) -> Option<f64> {v.as_f64().filter(|n| n.is_finite())}
fn integer(v: &Value) -> Option<f64> {num(v).filter(|n| n.fract() == 0.0)}
pub fn validate(steps: &Value) -> Result<(), &'static str> {
    let steps = steps.as_array().filter(|s| !s.is_empty() && s.len() <= 8).ok_or("Expected 1–8 actions")?;
    for s in steps {
        let a = s["action"].as_str().filter(|a| ACTIONS.contains(a)).ok_or("Unsupported action")?;
        if matches!(a, "open" | "type" | "press" | "label") && !s["text"].as_str().is_some_and(|t| !t.is_empty() && t.encode_utf16().count() <= 5000) {return Err("Invalid text");}
        if a == "open" && !s["text"].as_str().is_some_and(|t| APPS.contains(&t)) {return Err("Unsupported app");}
        if a == "scroll" && !integer(&s["dy"]).is_some_and(|n| n.abs() <= 3000.0) {return Err("Invalid scroll amount");}
        if a == "record" && !integer(&s["seconds"]).is_some_and(|n| (1.0..=15.0).contains(&n)) {return Err("Record 1–15 seconds");}
        if matches!(a, "move" | "label" | "line" | "box" | "copy_region") || !s["x"].is_null() || !s["y"].is_null() {
            if ![&s["x"], &s["y"]].iter().all(|v| num(v).is_some_and(|n| (0.0..=1000.0).contains(&n))) {return Err("Invalid position");}
        }
        if matches!(a, "box" | "line" | "copy_region") {
            let region = || Some((num(&s["x"])?, num(&s["y"])?, num(&s["w"])?, num(&s["h"])?));
            if !region().is_some_and(|(x,y,w,h)| w > 0.0 && h > 0.0 && x+w <= 1000.0 && y+h <= 1000.0) {return Err("Invalid region");}
        }
    }
    Ok(())
}
#[derive(Default)]
pub struct LocalCommands { previous: Option<(u64,i64)> }
impl LocalCommands {
    pub fn reset(&mut self) {self.previous = None;}
    pub fn parse(&mut self, input: &str, language: &str, platform: &str, now_ms: u64) -> Option<Value> {
        if let Some((then, direction)) = self.previous.take() {
            if now_ms.saturating_sub(then) < 15_000 && matches!(spoken(input).as_str(), "a little more" | "a bit more" | "scroll a little more") {return Some(scroll(direction*200));}
        }
        local(input, language, platform)
    }
    pub fn completed(&mut self, step: &Value, now_ms: u64) {
        if step["action"] == "scroll" {if let Some(dy) = step["dy"].as_f64().filter(|v| *v != 0.0) {self.previous = Some((now_ms,if dy > 0.0 {1} else {-1}));}}
    }
}
