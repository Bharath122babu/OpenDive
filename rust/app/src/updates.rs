use serde_json::{Value,json};
use regex::Regex;
use std::sync::OnceLock;
fn version(v:&str)->Option<[u32;3]>{
    static RE:OnceLock<Regex>=OnceLock::new();
    if !RE.get_or_init(||Regex::new(r"^(0|[1-9][0-9]{0,7})\.(0|[1-9][0-9]{0,7})\.(0|[1-9][0-9]{0,7})$").unwrap()).is_match(v){return None;}
    let mut p=v.split('.').map(|x|x.parse::<u32>().ok());Some([p.next()??,p.next()??,p.next()??])
}
pub fn find_update(releases:&Value,current:&str,platform:&str,arch:&str)->Result<Value,&'static str>{
    let mut highest=version(current).ok_or("Unexpected release data.")?;
    let releases=releases.as_array().ok_or("Unexpected release data.")?;
    let mut best=Value::Null;
    for r in releases{
        if truthy(&r["draft"])||truthy(&r["prerelease"]){continue;}
        let Some(v)=r["tag_name"].as_str().and_then(|v|v.strip_prefix('v')) else{continue;};
        let Some(n)=version(v) else{continue;};if n<=highest{continue;}
        let assets=r["assets"].as_array().ok_or("Unexpected release data.")?;
        let contains=|name:&str|assets.iter().any(|a|a["state"]=="uploaded"&&a["name"]==name);
        let (suffix,manifest)=match platform{
            "darwin"=>(format!("mac-{arch}.zip"),"latest-mac.yml".into()),
            "win32"=>(format!("win-{arch}-Setup.exe"),"latest.yml".into()),
            "linux"=>(format!("linux-{arch}.AppImage"),if arch=="x64"{"latest-linux.yml".into()}else{format!("latest-linux-{arch}.yml")}),
            _=>continue,
        };
        let file=format!("Opensky-{v}-{suffix}");let manual=match platform{"linux"=>format!("Opensky-{v}-linux-{arch}.tar.gz"),"darwin"=>format!("Opensky-{v}-mac-{arch}.dmg"),_=>file.clone()};
        if !contains(&file)&&!contains(&manual){continue;}
        highest=n;best=json!({"version":v,"file":file,"automatic":contains(&file)&&contains(&manifest)});
    }
    Ok(best)
}
pub fn truthy(v:&Value)->bool{match v{Value::Null=>false,Value::Bool(b)=>*b,Value::Number(n)=>n.as_f64().is_some_and(|x|x!=0.0),Value::String(s)=>!s.is_empty(),_=>true}}
pub fn verify_manifest(info:&Value,target:&Value)->Result<(),&'static str>{
    const ERR:&str="The update manifest does not match the release.";
    let file=target["file"].as_str().ok_or(ERR)?;let dmg=file.strip_suffix(".zip").map(|s|format!("{s}.dmg")).unwrap_or_else(||file.into());
    let files=info["files"].as_array().ok_or(ERR)?;
    static RE:OnceLock<Regex>=OnceLock::new();let re=RE.get_or_init(||Regex::new(r"^[a-zA-Z0-9+/]{86}==$" ).unwrap());
    if info["version"]!=target["version"]||!files.iter().any(|f|f["url"]==file)||files.iter().any(|f|!(f["url"]==file||f["url"]==dmg.as_str())||!f["sha512"].as_str().is_some_and(|s|re.is_match(s))){return Err(ERR);}
    Ok(())
}

/// Compare downloaded bytes against a digest from an independently trusted
/// release manifest. This is integrity checking, not publisher authentication.
/// Installation remains disabled; no download or execution is performed here.
pub fn verify_asset(mut input:impl std::io::Read,expected_base64:&str,max_bytes:u64)->Result<u64,&'static str>{
    use sha2::{Sha512,Digest};
    use base64::{Engine,engine::general_purpose::STANDARD};
    let expected=STANDARD.decode(expected_base64).map_err(|_|"Invalid SHA-512 digest")?;
    if expected.len()!=64{return Err("Invalid SHA-512 digest");}
    let mut digest=Sha512::new();let mut buf=[0u8;64*1024];let mut total=0u64;
    loop{let n=input.read(&mut buf).map_err(|_|"Update read failed")?;if n==0{break;}
        total=total.checked_add(n as u64).filter(|n|*n<=max_bytes).ok_or("Update exceeds size limit")?;
        digest.update(&buf[..n]);}
    if digest.finalize().as_slice()!=expected.as_slice(){return Err("Update digest mismatch");} Ok(total)
}
