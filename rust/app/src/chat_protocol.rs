//! A deterministic ChatCompletions turn replay. Frames, responses and action
//! outcomes are supplied by a test host; this module never performs desktop I/O.
//! Source: app/chat-completions.js ask(), close() and provider options.
use crate::{catalog,commands,gateway::normalize_base_url,i18n::{js_space,js_string},updates::truthy};
use serde_json::{json,Value};
fn s(v:&Value)->&str {v.as_str().unwrap_or("")}
fn event(events:&mut Vec<Value>,name:&str,value:Value){events.push(json!({"event":name,"value":value}));}
fn run(q:&Value,history:&mut Vec<Value>,events:&mut Vec<Value>)->Result<(),String>{
    let (label,endpoint)=match s(&q["provider"]){
        "openrouter"=>("OpenRouter","https://openrouter.ai/api/v1/chat/completions".into()),
        "vercel"=>("Vercel AI Gateway","https://ai-gateway.vercel.sh/v1/chat/completions".into()),
        "custom"=>("Custom gateway",format!("{}/chat/completions",normalize_base_url(s(&q["baseUrl"]))?)),
        _=>return Err("Unknown provider".into())
    };
    let text=&q["text"];
    let prompt=if truthy(&q["audio"]) {
        let mut a=json!({"type":"input_audio","input_audio":{"format":"wav"}});
        if let Some(data)=s(&q["audio"]).split(',').nth(1){a["input_audio"]["data"]=json!(data);}
        a
    } else {json!({"type":"text","text":text})};
    let instructions=include_str!("../fixtures/instructions.txt");
    let mut messages=vec![json!({"role":"system","content":format!("{}\n{}",instructions.trim_end_matches('\n'),js_string(&q["preferences"]))})];
    messages.extend(history.iter().cloned());
    let tool:Value=serde_json::from_str(include_str!("../fixtures/desktop-tool.json")).unwrap();
    let mut tool_index=0usize;
    for i in 0usize..20 {
        event(events,"arm",Value::Null);event(events,"status",json!("Looking…"));event(events,"frame",Value::Null);
        if q["abort"]==format!("frame:{i}"){return Ok(());}
        let url=q["frames"].get(i).ok_or("No scripted frame")?;
        let content=json!([if i==0{prompt.clone()}else{json!({"type":"text","text":"Updated screen after your actions."})}, {"type":"image_url","image_url":{"url":url}}]);
        messages.push(json!({"role":"user","content":content}));
        event(events,"status",json!("Thinking…"));
        let mut headers=json!({"Content-Type":"application/json"});
        if truthy(&q["key"]){headers["Authorization"]=json!(format!("Bearer {}",js_string(&q["key"])));}
        if q["provider"]=="openrouter"{headers["X-Title"]=json!("Opensky");}
        let mut body=json!({"model":q["model"],"messages":messages,"tools":[{"type":"function","function":{"name":tool["name"],"description":tool["description"],"parameters":tool["parameters"]}}]});
        if q["provider"]=="openrouter"{body.as_object_mut().unwrap().extend(catalog::router_options(s(&q["model"])).as_object().unwrap().clone());}
        event(events,"request",json!({"url":endpoint,"method":"POST","redirect":"error","headers":headers,"body":body}));
        let response=q["responses"].get(i).ok_or("No scripted response")?;
        if q["abort"]==format!("request:{i}"){return Ok(());}
        if let Some(error)=response["error"].as_str(){return Err(error.into());}
        let status=response["status"].as_u64().unwrap_or(200);
        if !(200..300).contains(&status){return Err(match status{401=>format!("Check your {label} API key."),402=>format!("{label} needs more credits."),429=>format!("{label} rate limit reached. Try again shortly."),_=>format!("{label} returned {status}. Check model availability.")});}
        let message=&response["body"]["choices"][0]["message"];
        if !truthy(message){return Err(format!("No response from {label}."));}
        let calls=message["tool_calls"].as_array();
        if calls.map_or(true,|a|a.is_empty()){
            let answer=message["content"].as_str().filter(|s|!s.trim_matches(js_space).is_empty()).ok_or("No answer from this model.")?;
            history.push(json!({"role":"user","content":if truthy(text){text.clone()}else{json!("Previous spoken request")}}));
            history.push(json!({"role":"assistant","content":answer}));
            if history.len()>8 {history.drain(..history.len()-8);}
            event(events,"done",json!(answer));return Ok(());
        }
        let calls=calls.unwrap();
        if calls.len()!=1||!truthy(&calls[0]["id"])||calls[0]["function"]["name"]!=tool["name"]{return Err("Unsupported tool request.".into());}
        let call=&calls[0];
        let args:Value=serde_json::from_str(s(&call["function"]["arguments"])).map_err(|_|"Invalid tool arguments")?;
        commands::validate(&args["steps"])?;
        event(events,"act",args["steps"].clone());
        let result=q["results"].get(tool_index).cloned().unwrap_or(Value::Null);tool_index+=1;
        if q["abort"]==format!("act:{i}"){return Ok(());}
        messages.last_mut().unwrap()["content"].as_array_mut().unwrap().pop();
        messages.push(message.clone());messages.push(json!({"role":"tool","tool_call_id":call["id"],"content":if truthy(&result){result}else{json!("Executed")}}));
    }
    Err("Paused after 20 steps.".into())
}
pub fn trace(q:&Value)->Value{
    let mut history=q["history"].as_array().cloned().unwrap_or_default();let mut events=Vec::new();
    if let Err(error)=run(q,&mut history,&mut events){history.clear();event(&mut events,"error",json!(error));}
    json!({"events":events,"history":history})
}
