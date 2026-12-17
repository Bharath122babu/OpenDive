//! Platform permission decisions; no operating-system prompts are issued here.
use serde_json::{json,Value};
use crate::updates::truthy;
pub fn permissions(q:&Value)->Value {
    let platform=q["platform"].as_str().unwrap_or("");
    if platform=="darwin" {return json!({"input":if truthy(&q["trusted"]){"ready"}else{"allow"},"screen":if q["screen"]=="granted"{"ready"}else{"allow"},"mic":match q["mic"].as_str(){Some("granted")=>"ready",Some("denied")=>"settings",Some("restricted")=>"restricted",_=>"allow"},"detail":"Allow Accessibility to click and type."});}
    if platform=="win32"{return json!({"input":"ready","screen":"test","mic":"test","detail":"Standard apps only. Windows protects elevated windows."});}
    let hypr=truthy(&q["hypr"]);let has=|bin:&str|q["bins"].as_array().is_some_and(|a|a.iter().any(|v|v==bin));
    let needed: &[&str]=if hypr{&["hyprctl","wtype","wlrctl"]}else{&["xdotool"]};
    let missing:Vec<_>=needed.iter().copied().filter(|bin|!has(bin)).collect();
    let unsupported=truthy(&q["env"]["WAYLAND_DISPLAY"])&&!hypr;let no_grim=hypr&&!has("grim");
    json!({"input":if unsupported||!missing.is_empty(){"help"}else{"ready"},"screen":if no_grim{"help"}else{"test"},"mic":"test","detail":if unsupported{"Use Hyprland or an X11 session.".to_owned()}else if !missing.is_empty(){format!("Install {} and recheck.",missing.join(", "))}else if hypr{"Hyprland tools found. Use one display.".to_owned()}else{"X11 input via xdotool.".to_owned()},"screenDetail":if no_grim{Some("Install grim to capture your display.")}else{None}})
}
pub fn microphone(q:&Value)->Value {
    let mut events=vec![json!("status")];let status=q["status"].as_str().unwrap_or("");
    let result=if status=="granted"{None}else if status=="restricted"{Some("Microphone access is restricted by this Mac’s policy.")}else{
        let granted=if status!="denied"{events.push(json!("ask"));truthy(&q["granted"])}else{false};
        if granted{None}else{if status=="denied"&&truthy(&q["openSettings"]){events.push(json!("settings"));}Some("Turn on Opensky in System Settings → Privacy & Security → Microphone. Then quit and reopen Opensky.")}
    };json!({"events":events,"error":result})
}
