#![cfg(feature="replay-tools")]
use opensky_rust::replay::dispatch;
use serde_json::Value;
// JavaScript numbers have no integer/float distinction. Object key order is
// unobservable in this JSON adapter. All other values and array order are exact.
fn equal(a:&Value,b:&Value)->bool{match(a,b){(Value::Number(a),Value::Number(b))=>a.as_f64()==b.as_f64(),(Value::Array(a),Value::Array(b))=>a.len()==b.len()&&a.iter().zip(b).all(|(a,b)|equal(a,b)),(Value::Object(a),Value::Object(b))=>a.len()==b.len()&&a.iter().all(|(k,v)|b.get(k).is_some_and(|w|equal(v,w))),_=>a==b}}
fn check(input:&str){let mut failures=Vec::new();let mut count=0;for line in input.lines(){if line.trim().is_empty(){continue;}count+=1;let row:Value=serde_json::from_str(line).unwrap();let actual=dispatch(&row["query"]);if !equal(&actual,&row["expected"]){failures.push(format!("case {count}: {}\nexpected {}\nactual {actual}",row["query"],row["expected"]));}}assert!(count>0);assert!(failures.is_empty(),"{} of {count} mismatches:\n{}",failures.len(),failures.iter().take(20).cloned().collect::<Vec<_>>().join("\n"));}
#[test]fn original_command_replay(){check(include_str!("../fixtures/oracle.jsonl"));}
#[test]fn expanded_original_replay(){check(include_str!("../fixtures/extra.jsonl"));}
#[test]fn held_out_original_replay(){check(include_str!("../fixtures/held-out.jsonl"));}

#[test]fn v3_sync_replay(){check(include_str!("../fixtures/v3-sync.jsonl"));}
#[test]fn v3_effect_trace_replay(){check(include_str!("../fixtures/v3-effects.jsonl"));}

#[test]fn realtime_stateful_simulation_replay(){check(include_str!("../fixtures/realtime-simulation.jsonl"));}
