use opensky_rust::replay::dispatch;
use serde_json::{json,Value};
use std::io::{self,BufRead};
fn main(){for line in io::stdin().lock().lines(){let Ok(line)=line else{break;};let output=match serde_json::from_str::<Value>(&line){Ok(v)=>dispatch(&v),Err(_)=>json!({"error":"Invalid JSON"})};println!("{output}");}}
