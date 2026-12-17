use serde_json::{Value,json,Map};
use crate::{gateway::normalize_base_url,updates::truthy};
const SLOTS:[(&str,&str,&str);6]=[
    ("api","secret","OPENAI_API_KEY"),("vercel","gatewaySecret","AI_GATEWAY_API_KEY"),("custom","customSecret","OPENSKY_CUSTOM_API_KEY"),("openrouter","routerSecret","OPENROUTER_API_KEY"),("routerlive","routerSecret","OPENROUTER_API_KEY"),("gemini","geminiSecret","GEMINI_API_KEY")
];
pub fn defaults()->Value{json!({"api":"gpt-realtime-2.1","vercel":"google/gemini-4-neon-fast","custom":"","openrouter":"google/gemini-4-neon","gemini":"gemini-4-live","routerlive":"google/gemini-3.8-live","ollama":"qwen3-vl:2b-instruct","studio":"","minicpm":"MiniCPM-o 4.5","chatgpt":""})}
pub fn live_models()->Value{json!({"gemini":["gemini-4-live","gemini-3.8-live"],"routerlive":["google/gemini-3.8-live"]})}
pub fn available_key(config:&Value,env:&Value)->Value{
    for id in ["gemini","api","openrouter","vercel"]{
        let (_,slot,var)=SLOTS.iter().copied().find(|s|s.0==id).unwrap();
        if truthy(&config[slot])||truthy(&env[var]){return json!(id);}
    }Value::Null
}
pub fn model_settings(config:&Value,env:&Value)->Value{
    let mut result=defaults();if truthy(&config["model"]){result["ollama"]=config["model"].clone();}if truthy(&env["OPENSKY_MODEL"]){result["api"]=env["OPENSKY_MODEL"].clone();}
    if let Some(models)=config["models"].as_object(){result.as_object_mut().unwrap().extend(models.clone());}result
}
fn custom_env_root(env:&Value)->String{
    if !truthy(&env["OPENSKY_CUSTOM_API_KEY"]){return String::new();}
    env["OPENSKY_CUSTOM_BASE_URL"].as_str().and_then(|s|normalize_base_url(s).ok()).unwrap_or_default()
}
pub fn credentials(config:&Value,env:&Value)->Value{
    let root=custom_env_root(env);let mut result=Map::new();
    for (id,slot,var) in SLOTS{
        let active=truthy(&env[var])&&(id!="custom"||(truthy(&config["customBaseUrl"])&&config["customBaseUrl"]==root.as_str()));
        let mut item=json!({"saved":truthy(&config[slot]),"env":if active{Some(var)}else{None}});if id=="custom"{item["envBaseUrl"]=json!(root);}result.insert(id.into(),item);
    }Value::Object(result)
}
fn has(value:&Value,needle:&str)->bool{value.as_array().is_some_and(|a|a.iter().any(|v|v==needle))}
pub fn codex_models(data:&Value)->Value{
    let mut out=Vec::new();for m in data.as_array().into_iter().flatten(){
        if !has(&m["inputModalities"],"image")||truthy(&m["hidden"]){continue;}
        let tiers:Vec<_>=m["serviceTiers"].as_array().into_iter().flatten().filter(|t|matches!(t["id"].as_str(),Some("priority"|"ultrafast"))).map(|t|{let mut o=Map::new();for k in ["id","name"]{if let Some(v)=t.get(k){o.insert(k.into(),v.clone());}}Value::Object(o)}).collect();
        let mut v=json!({"audio":has(&m["inputModalities"],"audio"),"preferred":truthy(&m["isDefault"]),"tiers":tiers});if let Some(id)=m.get("model"){v["id"]=id.clone();}out.push(v);
    }
    out.sort_by_key(|m|(!truthy(&m["audio"]),!truthy(&m["preferred"])));json!(out)
}
// readKey/saveConfig and live clients need OS secret storage and I/O; not implemented here.

/// Storage is an explicit boundary: the platform adapter must encrypt/decrypt using its OS key store.
pub trait SecretStorage {
    fn encryption_available(&self)->bool;
    fn backend(&self)->Option<&str>;
    fn encrypt(&mut self, plaintext:&str)->Result<Vec<u8>,String>;
    fn decrypt(&mut self, ciphertext:&[u8])->Result<String,String>;
}
fn active_variable(id:&str,config:&Value,env:&Value)->Option<&'static str> {
    let (_,_,var)=SLOTS.iter().copied().find(|s|s.0==id)?;
    if id=="custom" && (!truthy(&config["customBaseUrl"])||config["customBaseUrl"]!=custom_env_root(env).as_str()) {return None;}
    truthy(&env[var]).then_some(var)
}
pub fn read_key(id:&str,config:&Value,storage:&mut impl SecretStorage,env:&Value)->Result<Value,String>{
    use base64::{engine::general_purpose::STANDARD,Engine as _};
    let Some((_,slot,_))=SLOTS.iter().copied().find(|s|s.0==id) else {return Ok(Value::Null);};
    if let Some(var)=active_variable(id,config,env){return Ok(env[var].clone());}
    if !truthy(&config[slot]){return Ok(json!(""));}
    let cipher=STANDARD.decode(config[slot].as_str().unwrap_or("")).map_err(|e|e.to_string())?;
    let secret=storage.decrypt(&cipher)?;
    if id!="custom"{return Ok(json!(secret));}
    let prefix=format!("{}\n",config["customBaseUrl"].as_str().unwrap_or("undefined"));
    Ok(json!(secret.strip_prefix(prefix.as_str()).unwrap_or("")))
}
fn valid_model(id:&str,model:&Value)->bool {
    let Some(model_str)=model.as_str() else{return false;};
    match id {
        "studio"=>crate::local_services::studio_id(model),
        "minicpm"=>model_str=="MiniCPM-o 4.5",
        "custom"=>!model_str.trim_matches(crate::i18n::js_space).is_empty() && model_str.chars().count()<=256 && !model_str.chars().any(|c|c.is_control()),
        _=>!model_str.is_empty()&&model_str.len()<=160&&model_str.bytes().all(|c|c.is_ascii_alphanumeric()||b"~._:/-".contains(&c))
    }
}
pub fn save_config(config:&Value,prefs:&Value,storage:&mut impl SecretStorage,env:&Value)->Result<Value,String>{
    use base64::{engine::general_purpose::STANDARD,Engine as _};
    let id=prefs["provider"].as_str().unwrap_or("");
    let model=&prefs["model"];
    if defaults().get(id).is_none(){return Err("Unknown connection.".into());}
    if !valid_model(id,model){return Err("Choose a model first.".into());}
    if id=="ollama"&&!crate::local_services::local_model(model){return Err("Use a locally installed model.".into());}
    if let Some(live)=live_models().get(id){if !live.as_array().unwrap().contains(model){return Err("Select a supported Gemini Live model.".into());}}
    let mut next=Value::Object(config.as_object().cloned().unwrap_or_default());
    next["provider"]=json!(id);
    let mut models=config["models"].as_object().cloned().unwrap_or_default();models.insert(id.into(),model.clone());next["models"]=Value::Object(models);
    next["slow"]=json!(truthy(&prefs["slow"]));
    next["localVoice"]=json!(if id=="chatgpt"&&prefs["localVoice"].is_boolean(){truthy(&prefs["localVoice"])}else{truthy(&config["localVoice"])});
    if id=="chatgpt"{next["speed"]=json!(if matches!(prefs["speed"].as_str(),Some("priority"|"ultrafast")){prefs["speed"].as_str().unwrap()}else{""});}
    next["language"]=json!(crate::languages::language_code(prefs.get("language").filter(|v|!v.is_null()).unwrap_or(&config["language"]).as_str().unwrap_or("")));
    let preference=prefs["preferences"].as_str().ok_or("Invalid preferences")?;
    let utf16:Vec<u16>=preference.encode_utf16().take(3000).collect();
    next["preferences"]=json!(String::from_utf16_lossy(&utf16));
    next["onboarded"]=json!(true);next["autoListen"]=json!(truthy(&prefs["autoListen"]));
    if id=="custom"{
        next["customBaseUrl"]=json!(normalize_base_url(prefs["baseUrl"].as_str().unwrap_or(""))?);
        if config["customBaseUrl"]!=next["customBaseUrl"]{next.as_object_mut().unwrap().remove("customSecret");if truthy(&config["customBaseUrl"]){next["autoListen"]=json!(false);}}
    }
    if let Some((_,slot,var))=SLOTS.iter().copied().find(|s|s.0==id){
        let remove=truthy(&prefs["remove"]);let key=prefs["key"].as_str().unwrap_or("");
        if remove{next.as_object_mut().unwrap().remove(slot);}
        if !key.is_empty(){
            if active_variable(id,&next,env).is_some(){return Err("The environment key is active.".into());}
            if id!="vercel"&&id!="custom"&&(key.starts_with("vck_")||key.starts_with("vck-")){return Err("Choose Vercel AI Gateway for this key.".into());}
            if id=="vercel"&&["sk-","AIza","AQ.","vcp_"].iter().any(|p|key.starts_with(*p)){return Err("Use a Vercel AI Gateway API key.".into());}
            if id=="api"&&key.starts_with("sk-or-"){return Err("Choose OpenRouter for this key.".into());}
            if slot=="routerSecret"&&!key.starts_with("sk-or-"){return Err("Use an OpenRouter key beginning with sk-or-.".into());}
            if id=="gemini"&&key.starts_with("sk-"){return Err("Use a Gemini API key from Google AI Studio.".into());}
            if id=="api"&&(key.starts_with("AIza")||key.starts_with("AQ.")){return Err("Choose Gemini Live · Google for this key.".into());}
            if !storage.encryption_available()||storage.backend()==Some("basic_text"){
                return Err(if id=="custom"{"Unlock the system key store or set both OPENSKY_CUSTOM_BASE_URL and OPENSKY_CUSTOM_API_KEY.".into()}else{format!("Unlock the system key store or set {var}.")});
            }
            let secret=if id=="custom"{format!("{}\n{key}",next["customBaseUrl"].as_str().unwrap())}else{key.to_owned()};
            next[slot]=json!(STANDARD.encode(storage.encrypt(&secret)?));
        }
        if id!="custom"&&!truthy(&env[var])&&!truthy(&next[slot])&&!remove{
            let name=match id{"api"=>"OpenAI","vercel"=>"Vercel AI Gateway","openrouter"|"routerlive"=>"OpenRouter","gemini"=>"Google Gemini",_=>unreachable!()};return Err(format!("Enter your {name} API key."));
        }
        if remove&&key.is_empty(){next["autoListen"]=json!(false);}
    }
    Ok(next)
}
