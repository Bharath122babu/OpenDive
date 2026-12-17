"""Install the existing Rust slice into a generated N-API bridge crate.
The generated wrapper is untouched. Refuse unexpected generated signatures.
"""
import argparse,pathlib,json,re,subprocess
p=argparse.ArgumentParser();p.add_argument('crate',type=pathlib.Path);p.add_argument('ops',type=pathlib.Path);a=p.parse_args();c=a.crate.resolve();core=pathlib.Path(__file__).resolve().parent.parent
port=c/'src'/'port.rs';text=port.read_text();
if not re.search(r'pub\s+fn\s+evaluate\s*\(\s*input\s*:\s*String\s*\)\s*->\s*Result\s*<\s*String\s*,\s*String\s*>',text):
    raise SystemExit('Unexpected bridge signature. Inspect generated src/port.rs manually; nothing changed.')
subprocess.run(['cargo','add','--path',str(core),'--features','replay-tools'],cwd=c,check=True);subprocess.run(['cargo','add','serde_json@1'],cwd=c,check=True)
ops=json.loads(a.ops.read_text());pat=' | '.join(json.dumps(op) for op in ops)
port.write_text('''use serde_json::Value;
fn canonical(value: Value) -> Value {
    match value {
        Value::Array(a) => Value::Array(a.into_iter().map(canonical).collect()),
        Value::Object(o) => Value::Object(o.into_iter().map(|(k,v)|(k,canonical(v))).collect()),
        Value::Number(n) => {
            if let Some(x)=n.as_f64() {
                if x.fract()==0.0 && x.abs()<=9007199254740991.0 { return Value::from(x as i64); }
            }
            Value::Number(n)
        },
        other => other,
    }
}
pub fn evaluate(input: String) -> Result<String,String> {
    let q:Value=match serde_json::from_str(&input){Ok(v)=>v,Err(_)=>return Ok(r#"{"error":"Invalid JSON"}"#.into())};
    if !matches!(q["op"].as_str(), Some('''+pat+''')) {return Ok(r#"{"error":"Unknown operation"}"#.into());}
    serde_json::to_string(&canonical(opensky_rust::replay::dispatch(&q))).map_err(|e|e.to_string())
}
''')
