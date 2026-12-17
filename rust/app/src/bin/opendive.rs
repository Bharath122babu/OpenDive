//! User-facing local runtime entrypoint. Explicit local discovery, file-based
//! speech recognition, and command preview. No autonomous desktop actions.
use opensky_rust::{commands,local_http::LocalHttp,settings::{Settings,LocalProvider}};
use base64::{engine::general_purpose::STANDARD,Engine};
use serde_json::{json,Map,Value};
use std::{fs::File,io::Read,path::Path};
const MAX_WAV:u64=4*1024*1024;
fn platform()->&'static str{if cfg!(target_os="macos"){"darwin"}else if cfg!(target_os="windows"){"win32"}else{"linux"}}
fn env()->Value{let mut m=Map::new();for name in ["OPENSKY_STUDIO_PORT","OPENSKY_WHISPER_PORT","OPENSKY_OLLAMA_PORT","OPENSKY_MINICPM_PORT"]{if let Ok(v)=std::env::var(name){m.insert(name.into(),json!(v));}}Value::Object(m)}
fn usage(){println!("OpenDive 0.6 — local runtime preview (not the full desktop agent)\n  opendive preview <language-code> <command>\n  opendive discover <ollama|studio|minicpm>\n  opendive transcribe <language-code> <wav-file>\n  opendive config show <settings-file>\n  opendive config set <settings-file> <ollama|studio|minicpm> <language-code> <model>\n  opendive discover-config <settings-file>\n\nNo automatic microphone/screen capture or input injection. Transcription sends the explicitly chosen file only to the configured loopback Whisper service.");}
async fn run()->Result<(),String>{
    let args:Vec<String>=std::env::args().skip(1).collect();
    match args.first().map(String::as_str){
        None|Some("help"|"--help"|"-h")=>usage(),
        Some("preview") if args.len()>=3=>{
            let input=args[2..].join(" ");if input.len()>32_768{return Err("Command too large".into());}
            let step=commands::local(&input,&args[1],platform()).ok_or("No exact local command recognized")?;
            let steps=json!([step]);commands::validate(&steps)?;println!("{}",serde_json::to_string_pretty(&steps).map_err(|e|e.to_string())?);
        },
        Some("discover") if args.len()==2=>{
            let info=LocalHttp::new(env())?.discover(&args[1],true).await?;println!("{}",serde_json::to_string_pretty(&info).map_err(|e|e.to_string())?);
        },
        Some("config") if args.len()==3 && args[1]=="show"=>{
            let settings=Settings::load(Path::new(&args[2])).map_err(|e|e.to_string())?;
            println!("{}",serde_json::to_string_pretty(&settings).map_err(|e|e.to_string())?);
        },
        Some("config") if args.len()==6 && args[1]=="set"=>{
            let provider=match args[3].as_str(){"ollama"=>LocalProvider::Ollama,"studio"=>LocalProvider::Studio,"minicpm"=>LocalProvider::Minicpm,_=>return Err("Invalid local provider".into())};
            let settings=Settings{provider,language:args[4].clone(),model:args[5].clone()};
            settings.save(Path::new(&args[2])).map_err(|e|e.to_string())?;println!("Settings saved (no credentials).");
        },
        Some("discover-config") if args.len()==2=>{
            let settings=Settings::load(Path::new(&args[1])).map_err(|e|e.to_string())?;
            let info=LocalHttp::new(env())?.discover(settings.provider.id(),true).await?;
            println!("{}",serde_json::to_string_pretty(&info).map_err(|e|e.to_string())?);
        },
        Some("transcribe") if args.len()==3=>{
            let file=File::open(&args[2]).map_err(|_|"Cannot open WAV file")?;let mut bytes=Vec::new();file.take(MAX_WAV+1).read_to_end(&mut bytes).map_err(|_|"Cannot read WAV file")?;
            if bytes.len() as u64>MAX_WAV||bytes.len()<44||&bytes[..4]!=b"RIFF"||&bytes[8..12]!=b"WAVE"{return Err("Invalid or oversized WAV file".into());}
            let audio=format!("data:audio/wav;base64,{}",STANDARD.encode(bytes));
            let result=LocalHttp::new(env())?.transcribe(&audio,&args[1]).await?;println!("{}",result.as_str().unwrap_or(""));
        },
        _=>{usage();return Err("Invalid arguments".into());}
    }Ok(())
}
#[tokio::main(flavor="current_thread")]
async fn main(){if let Err(e)=run().await{eprintln!("OpenDive: {e}");std::process::exit(1);}}
