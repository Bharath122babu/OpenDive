//! Pure message codecs: no transport or external actions.
use serde_json::{Value,json,Map};
use crate::updates::truthy;
#[derive(Clone,Copy,PartialEq,Eq)]
pub enum Wire{Google,Router}
fn component(s:&str)->String{
    let mut out=String::new();for b in s.bytes(){if b.is_ascii_alphanumeric()||b"-_.!~*'()".contains(&b){out.push(b as char);}else{out.push_str(&format!("%{b:02X}"));}}out
}
fn prompt(preferences:&str,platform:&str)->String{
    let os=match platform{"linux"=>"Linux","darwin"=>"macOS",_=>"Windows"};
    include_str!("../fixtures/instructions.txt").replacen("on Linux.",&format!("on {os}."),1)+"\nYou receive a live desktop view. Wait for a spoken or typed request. Never act on a screen change alone. Call desktop immediately without narration. Wait for its result and the new screen before the next batch. For a single action, call the tool once. Do not repeat a scroll, keypress, click or label while the interface is updating. After success reply with one short sentence.\nUser preferences: "+preferences
}
fn item(i:Value)->Value{json!({"type":"conversation.item.create","item":i})}
fn message(p:Value)->Value{item(json!({"type":"message","role":"user","content":[p]}))}
fn respond()->Value{json!({"type":"response.create"})}
impl Wire{
    pub fn connection(self,key:&str,model:&str)->Value{match self{
        Self::Google=>json!({"url":format!("wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent?key={}",component(key)),"rate":16000}),
        Self::Router=>json!({"url":format!("wss://openrouter.ai/api/alpha/realtime?model={}",component(model)),"rate":24000,"headers":{"Authorization":format!("Bearer {key}"),"X-Title":"Opensky"}}),
    }}
    pub fn setup(self,model:&str,preferences:&str,handle:&Value,platform:&str)->Value{
        let tool:Value=serde_json::from_str(include_str!("../fixtures/desktop-tool.json")).expect("tool schema");
        match self{
            Self::Google=>json!({"setup":{"model":format!("models/{model}"),"generationConfig":{"responseModalities":["AUDIO"]},"systemInstruction":{"parts":[{"text":prompt(preferences,platform)}]},"inputAudioTranscription":{},"outputAudioTranscription":{},"realtimeInputConfig":{"automaticActivityDetection":{"silenceDurationMs":260}},"contextWindowCompression":{"slidingWindow":{}},"sessionResumption":if truthy(handle){json!({"handle":handle})}else{json!({})},"tools":[{"functionDeclarations":[{"name":tool["name"],"description":tool["description"],"parametersJsonSchema":tool["parameters"],"behavior":"NON_BLOCKING"}]}]}}),
            Self::Router=>json!({"type":"session.update","session":{"type":"realtime","output_modalities":["audio"],"instructions":prompt(preferences,platform),"tools":[tool],"audio":{"input":{"format":{"type":"audio/pcm","rate":24000},"turn_detection":{"type":"server_vad","silence_duration_ms":260}}}}}),
        }
    }
    pub fn audio(self,data:&str)->Value{match self{Self::Google=>json!({"realtimeInput":{"audio":{"mimeType":"audio/pcm;rate=16000","data":data}}}),Self::Router=>json!({"type":"input_audio_buffer.append","audio":data})}}
    pub fn image(self,data:&str)->Value{match self{Self::Google=>json!({"realtimeInput":{"video":{"mimeType":"image/jpeg","data":data}}}),Self::Router=>message(json!({"type":"input_image","image_url":format!("data:image/jpeg;base64,{data}")}))}}
    pub fn text(self,text:&str,data:&str)->Value{match self{Self::Google=>json!([{"clientContent":{"turns":[{"role":"user","parts":[{"inlineData":{"mimeType":"image/jpeg","data":data}},{"text":text}]}],"turnComplete":true}}]),Self::Router=>json!([message(json!({"type":"input_text","text":text})),respond()])}}
    pub fn results(self,calls:&mut [Value],data:&str,finished:bool)->Result<Value,&'static str>{match self{
        Self::Google=>{if finished{for c in calls.iter_mut(){c["scheduling"]=json!("SILENT");}}else{let c=calls.last_mut().ok_or("Missing tool call")?;c["parts"]=json!([{"inlineData":{"mimeType":"image/jpeg","data":data}}]);}Ok(json!([{"toolResponse":{"functionResponses":calls}}]))},
        Self::Router=>{let mut out:Vec<_>=calls.iter().map(|c|item(json!({"type":"function_call_output","call_id":c["id"],"output":c["response"]["output"]}))).collect();if !finished{out.push(respond());}Ok(json!(out))}
    }}
    pub fn read(self,e:&Value)->Result<Value,String>{
        let mut o=Map::new();let copy=|o:&mut Map<String,Value>,k:&str,v:Option<&Value>|{if let Some(v)=v{o.insert(k.into(),v.clone());}};
        if self==Self::Google{
            let c=&e["serverContent"];
            let text=c["inputTranscription"]["text"].as_str().unwrap_or("");
            o.insert("ready".into(),json!(truthy(&e["setupComplete"])));copy(&mut o,"resume",e.get("sessionResumptionUpdate"));o.insert("renew".into(),json!(truthy(&e["goAway"])));o.insert("started".into(),json!(e["voiceActivity"]["type"]=="ACTIVITY_START"));o.insert("spoken".into(),json!(e["voiceActivity"]["type"]=="ACTIVITY_END"||!text.trim().is_empty()));
            copy(&mut o,"transcript",c["inputTranscription"].get("text"));copy(&mut o,"interrupted",c.get("interrupted"));copy(&mut o,"cancelled",e["toolCallCancellation"].get("ids"));copy(&mut o,"delta",c["outputTranscription"].get("text"));copy(&mut o,"calls",e["toolCall"].get("functionCalls"));
            if let Some(t)=c.get("turnComplete"){o.insert("done".into(),if truthy(t){json!(c["interactionStatus"]!="IN_PROGRESS")}else{t.clone()});}o.insert("error".into(),json!(truthy(&e["error"])));return Ok(Value::Object(o));
        }
        Ok(match e["type"].as_str().unwrap_or(""){
            "session.created"=>json!({"setup":true}),"session.updated"=>json!({"ready":true}),"input_audio_buffer.speech_started"=>json!({"started":true}),"input_audio_buffer.speech_stopped"=>json!({"spoken":true}),
            "conversation.item.input_audio_transcription.completed"=>{o.insert("spoken".into(),json!(!e["transcript"].as_str().unwrap_or("").trim().is_empty()));copy(&mut o,"transcript",e.get("transcript"));Value::Object(o)},
            "response.output_audio_transcript.delta"|"response.output_text.delta"=>{copy(&mut o,"delta",e.get("delta"));Value::Object(o)},
            "response.done"=>{let r=&e["response"];if r["status"]=="cancelled"{json!({"interrupted":true})}else if r["status"]!="completed"{json!({"error":true})}else{let mut calls=Vec::new();for c in r["output"].as_array().into_iter().flatten().filter(|c|c["type"]=="function_call"){
                let args=if c["status"]=="completed"{serde_json::from_str::<Value>(c["arguments"].as_str().unwrap_or("")).map_err(|e|e.to_string())?}else{Value::Null};let mut call=Map::new();copy(&mut call,"id",c.get("call_id"));copy(&mut call,"name",c.get("name"));call.insert("args".into(),args);calls.push(Value::Object(call));}if calls.is_empty(){json!({"done":true})}else{json!({"calls":calls})}}},
            "error"=>json!({"error":true}),"openrouter.session.cost"=>{copy(&mut o,"cost",e.get("cost_dollars"));Value::Object(o)},_=>json!({})
        })
    }
}
