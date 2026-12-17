use url::Url;
pub fn normalize_base_url(input: &str) -> Result<String, &'static str> {
    const INVALID: &str = "Enter a base URL like https://gateway.example.com/v1 without credentials, a query or a fragment.";
    let input = input.trim();
    let lower = input.to_ascii_lowercase();
    let authority = lower.strip_prefix("https://").or_else(|| lower.strip_prefix("http://")).ok_or(INVALID)?;
    if authority.is_empty() || authority.starts_with('/') || input.chars().any(|c| c.is_whitespace() || matches!(c, '\\' | '?' | '#')) {return Err(INVALID);}
    let u=Url::parse(input).map_err(|_| INVALID)?;
    if !u.username().is_empty() || u.password().is_some() || u.host_str().is_none() {return Err(INVALID);}
    if u.scheme()=="http" && !matches!(u.host_str(),Some("localhost"|"127.0.0.1"|"[::1]")) {return Err("Use HTTPS for remote gateways. HTTP is only allowed on this computer.");}
    let mut path=u.path().trim_end_matches('/');
    if let Some(p)=path.strip_suffix("/chat/completions") {path=p.trim_end_matches('/');}
    if path.ends_with("/chat/completions") {return Err("Enter the base URL without repeated /chat/completions paths.");}
    Ok(format!("{}{}",u.origin().ascii_serialization(),path))
}
