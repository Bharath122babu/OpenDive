use serde_json::{Value,json};
pub fn chord(value:&str)->Result<Value,&'static str>{
    let value=value.to_lowercase();let mut parts:Vec<_>=value.split('+').map(str::trim).collect();let key=parts.pop().unwrap_or("");
    if parts.len()>4{return Err("Unsupported shortcut");}
    let mut mods=Vec::new();for p in parts{mods.push(match p{"ctrl"|"primary"=>"ctrl","alt"=>"alt","shift"=>"shift","meta"=>"super",_=>return Err("Unsupported shortcut")});}
    let key=match key{"enter"=>"Return","tab"=>"Tab","backspace"=>"BackSpace","space"=>"space","escape"=>"Escape","delete"=>"Delete","home"=>"Home","end"=>"End","left"=>"Left","up"=>"Up","down"=>"Down","right"=>"Right","pageup"=>"Prior","pagedown"=>"Next","-"=>"minus","="=>"equal",","=>"comma","."=>"period","/"=>"slash",k if k.len()==1&&k.as_bytes()[0].is_ascii_alphanumeric()=>k,_=>return Err("Unsupported shortcut")};Ok(json!({"mods":mods,"key":key}))
}
