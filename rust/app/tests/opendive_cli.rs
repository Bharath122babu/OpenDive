#![cfg(feature="live-minicpm")]
use std::process::Command;
#[test]
fn preview_uses_real_parser_and_refuses_unknown_input(){
    let binary=env!("CARGO_BIN_EXE_opendive");
    let result=Command::new(binary).args(["preview","en","scroll down"]).output().unwrap();
    assert!(result.status.success());let actual:serde_json::Value=serde_json::from_slice(&result.stdout).unwrap();
    assert_eq!(actual,serde_json::json!([{"action":"scroll","dy":600}]));
    let result=Command::new(binary).args(["preview","en","not an exact command"]).output().unwrap();assert!(!result.status.success());
}
#[test]
fn local_settings_roundtrip_through_cli(){
    let dir=tempfile::tempdir().unwrap();let path=dir.path().join("settings.json");let p=path.to_str().unwrap();let binary=env!("CARGO_BIN_EXE_opendive");
    assert!(Command::new(binary).args(["config","set",p,"ollama","en","qwen3-vl:2b-instruct"]).status().unwrap().success());
    let result=Command::new(binary).args(["config","show",p]).output().unwrap();assert!(result.status.success());
    let actual:serde_json::Value=serde_json::from_slice(&result.stdout).unwrap();assert_eq!(actual["provider"],"ollama");assert_eq!(actual["language"],"en");
}
