//! Live counterpart to app/local-services.js. Only validated loopback origins.
//! Cancellation is achieved by dropping the async future (no background tasks).
use crate::{languages::whisper_language,local_services::{endpoint,local_model},service_protocol};
use base64::{engine::general_purpose::STANDARD,Engine};
use serde_json::{json,Value};
use std::time::Duration;
use futures_util::future::join_all;
const MAX_JSON: usize = 4 * 1024 * 1024;
const MAX_WAV: usize = 4 * 1024 * 1024;
async fn bounded_json(mut response:reqwest::Response)->Result<Value,String>{
    if response.content_length().is_some_and(|n|n>MAX_JSON as u64){return Err("Local response exceeds byte limit".into());}
    let mut bytes=Vec::new();
    while let Some(chunk)=response.chunk().await.map_err(|e|e.to_string())? {
        if chunk.len()>MAX_JSON-bytes.len(){return Err("Local response exceeds byte limit".into());}
        bytes.extend_from_slice(&chunk);
    }
    serde_json::from_slice(&bytes).map_err(|e|e.to_string())
}

#[derive(Clone)]
pub struct LocalHttp { env:Value, client:reqwest::Client }
impl LocalHttp {
    pub fn new(env:Value)->Result<Self,String>{
        let client=reqwest::Client::builder().no_proxy().redirect(reqwest::redirect::Policy::none()).build().map_err(|e|e.to_string())?;
        Ok(Self{env,client})
    }
    async fn get(&self,service:&str,path:&str,data:Option<Value>)->Result<Value,String>{
        let url=format!("{}{path}",endpoint(service,&self.env)?);
        let request=match data {Some(v)=>self.client.post(url).json(&v),None=>self.client.get(url)};
        let response=request.timeout(Duration::from_secs(3)).send().await.map_err(|e|e.to_string())?;
        if !response.status().is_success(){return Err(format!("{service} returned {}",response.status().as_u16()));}
        bounded_json(response).await
    }
    pub async fn ready(&self,name:&str)->Result<(),String>{
        let health=self.get(name,"/health",None).await.unwrap_or(Value::Null);
        service_protocol::ready_result(name,&health,&self.env).map(|_|())
    }
    pub async fn studio_model(&self)->Result<String,String>{
        let result=self.get("studio","/v1/models",None).await;
        let failed=result.is_err();let data=result.unwrap_or(Value::Null);
        let id=service_protocol::studio_result(&data,&self.env,failed)?;
        id.as_str().map(str::to_owned).ok_or_else(||"Missing Studio model".into())
    }
    pub async fn verify_ollama(&self,model:&str)->Result<(),String>{
        if !local_model(&json!(model)){return Err("Choose a locally installed Ollama model.".into());}
        let result=self.get("ollama","/api/show",Some(json!({"model":model}))).await;
        let failed=result.is_err();let info=result.unwrap_or(Value::Null);
        service_protocol::ollama_result(&json!(model),&info,failed).map(|_|())
    }
    pub async fn whisper_ready(&self)->bool{self.ready("whisper").await.is_ok()}
    pub async fn discover(&self,provider:&str,check_speech:bool)->Result<Value,String>{
        if !matches!(provider,"ollama"|"studio"|"minicpm"){return Err("Unknown local provider.".into());}
        let models=async{
            match provider {
                "studio"=>self.studio_model().await.map(|m|vec![m]),
                "ollama"=>self.get("ollama","/api/tags",None).await.map(|list|service_protocol::tags(&list).as_array().unwrap().iter().filter_map(|v|v.as_str().map(str::to_owned)).collect()).map_err(|_|"Start Ollama to list installed models.".to_owned()),
                _=>self.ready("minicpm").await.map(|_|vec![]),
            }
        };
        let speech=async{if provider!="minicpm"&&check_speech{self.whisper_ready().await}else{false}};
        let (models,speech)=tokio::join!(models,speech);
        let (models,error)=match models {Ok(m)=>{let error=if provider=="ollama"&&m.is_empty(){"Install a local vision model in Ollama."}else{""};(m,error.to_owned())},Err(e)=>(vec![],e)};
        let speech=if provider=="minicpm"{error.is_empty()}else{speech};
        Ok(json!({"models":models,"error":error,"speech":speech}))
    }
    pub async fn local_setup(&self)->Result<Value,String>{
        let (ollama,studio,speech)=tokio::join!(self.discover("ollama",false),self.discover("studio",false),self.whisper_ready());
        let ollama=ollama?;let studio=studio?;
        let all:Vec<&str>=ollama["models"].as_array().into_iter().flatten().filter_map(Value::as_str).collect();
        let mut tags=vec![];
        for model in ["qwen3-vl:2b-instruct","qwen3-vl:4b-instruct"].into_iter().filter(|m|all.contains(m)).chain(all.iter().copied()){
            if !tags.contains(&model){tags.push(model);if tags.len()==4{break;}}
        }
        let checked=join_all(tags.iter().map(|id|self.verify_ollama(id))).await;
        let selected=tags.iter().zip(checked).find_map(|(id,result)|result.ok().map(|_|*id)).unwrap_or("");
        Ok(json!({"speech":speech,"ollama":selected,"studio":studio["models"][0].as_str().unwrap_or("")}))
    }
    /// Caller supplies a WAV data URL and controls cancellation by dropping the future.
    pub async fn transcribe(&self,wav:&str,language:&str)->Result<Value,String>{
        let token=whisper_language(language).ok_or("Whisper has no speech model for this language. Type a command or choose another connection.")?;
        let encoded=wav.strip_prefix("data:audio/wav;base64,").ok_or("Invalid WAV data URL")?;
        if encoded.len()>4*((MAX_WAV+2)/3){return Err("WAV exceeds byte limit".into());}
        let bytes=STANDARD.decode(encoded).map_err(|_|"Invalid WAV data URL")?;
        if bytes.len()>MAX_WAV{return Err("WAV exceeds byte limit".into());}
        let file=reqwest::multipart::Part::bytes(bytes).file_name("command.wav").mime_str("audio/wav").map_err(|e|e.to_string())?;
        let mut form=reqwest::multipart::Form::new().part("file",file).text("response_format","json").text("temperature","0").text("language",token.to_owned()).text("translate","false");
        if let Some(hint)=service_protocol::vocabulary(token){form=form.text("prompt",hint);}
        let url=format!("{}/inference",endpoint("whisper",&self.env)?);
        let result=self.client.post(url).multipart(form).timeout(Duration::from_secs(30)).send().await.map_err(|e|if e.is_connect(){"Local Whisper disconnected. Restart whisper-server and try again.".into()}else{e.to_string()})?;
        if !result.status().is_success(){return Err("Local speech recognition failed. Check whisper-server.".into());}
        let data=bounded_json(result).await?;
        service_protocol::transcript(&data["text"],language)
    }
}
