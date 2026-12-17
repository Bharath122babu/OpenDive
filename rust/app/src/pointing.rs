use serde_json::{Value,json};
use regex::Regex;
use std::sync::OnceLock;
fn clean(s:&str)->String {
    static RE:OnceLock<Regex>=OnceLock::new();
    RE.get_or_init(||Regex::new("[^a-z0-9]+").unwrap()).replace_all(&s.to_lowercase()," ").trim().to_owned()
}
// Pure OCR matching only. No screenshots or pointer actions are performed here.
pub fn match_label(words:&Value,target:&str,width:f64,height:f64)->Value {
    let mut name=clean(target);
    if let Some(n)=name.strip_prefix("the "){name=n.to_owned();}
    for suffix in [" button"," tab"," link"] {if let Some(n)=name.strip_suffix(suffix){name=n.to_owned();break;}}
    if name.len()<2 || !target.is_ascii(){return Value::Null;}
    let mut line:Vec<(&Value,String)>=Vec::new(); let mut found=Vec::new();
    let number=|v:&Value|v.as_f64().unwrap_or(f64::NAN);
    for word in words.as_array().into_iter().flatten(){
        let text=clean(word["text"].as_str().unwrap_or(""));
        if !text.is_empty(){line.push((word,text));}
        if word["flags"].as_i64().unwrap_or(0)&2==0{continue;}
        if line.len()>1 && number(&line[0].0["confidence"])<0.65 && matches!(line[0].1.as_str(),"ii"|"ll"|"il"|"li"|"1"){line.remove(0);}
        if line.iter().map(|(_,t)|t.as_str()).collect::<Vec<_>>().join(" ")==name && line.iter().all(|(w,_)|number(&w["confidence"])>=0.78){
            let x=(500.0*(number(&line[0].0["rect"]["left"])+number(&line.last().unwrap().0["rect"]["right"]))/width+0.5).floor();
            let top=line.iter().map(|(w,_)|number(&w["rect"]["top"])).fold(f64::INFINITY,f64::min);
            let bottom=line.iter().map(|(w,_)|number(&w["rect"]["bottom"])).fold(f64::NEG_INFINITY,f64::max);
            let y=(500.0*(top+bottom)/height+0.5).floor();
            if (0.0..=1000.0).contains(&x)&&(0.0..=1000.0).contains(&y){found.push(json!({"x":x as i64,"y":y as i64}));}
        }
        line.clear();
    }
    if found.len()==1{found.remove(0)}else{Value::Null}
}
