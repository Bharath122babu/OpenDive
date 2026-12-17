#![cfg(feature="live-minicpm")]
use opensky_rust::local_http::LocalHttp;
use serde_json::json;
use tokio::{io::{AsyncReadExt,AsyncWriteExt},net::{TcpListener,TcpStream},time::{timeout,Duration}};

async fn read_request(mut tcp:TcpStream)->(TcpStream,String,Vec<u8>){
    let mut raw=vec![];while !raw.ends_with(b"\r\n\r\n"){let mut b=[0];tcp.read_exact(&mut b).await.unwrap();raw.push(b[0]);assert!(raw.len()<16384);}
    let header=String::from_utf8(raw).unwrap();let count=header.lines().find_map(|line|{let (k,v)=line.split_once(':')?;if k.eq_ignore_ascii_case("content-length"){v.trim().parse::<usize>().ok()}else{None}}).unwrap_or(0);
    assert!(count<1_000_000);let mut body=vec![0;count];tcp.read_exact(&mut body).await.unwrap();assert!(!header.to_ascii_lowercase().contains("authorization:"));(tcp,header,body)
}
async fn reply(mut tcp:TcpStream,status:&str,extra:&str,body:&str){
    tcp.write_all(format!("HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n{extra}\r\n{body}",body.len()).as_bytes()).await.unwrap();
}
#[tokio::test(flavor="current_thread")]
async fn local_http_real_requests_and_reject_redirect(){
 timeout(Duration::from_secs(10),async{
    let listener=TcpListener::bind("127.0.0.1:0").await.unwrap();let p=listener.local_addr().unwrap().port().to_string();
    let redirect_target=TcpListener::bind("127.0.0.1:0").await.unwrap();let destination=redirect_target.local_addr().unwrap();
    let server=tokio::spawn(async move{
        let (tcp,_)=listener.accept().await.unwrap();let (tcp,h,_)=read_request(tcp).await;assert!(h.starts_with("GET /v1/models "));reply(tcp,"200 OK","",r#"{"data":[{"id":"Qwen 4+test","owned_by":"monstarx-studio","capabilities":{"vision":true}}]}"#).await;
        let (tcp,_)=listener.accept().await.unwrap();let (tcp,h,b)=read_request(tcp).await;assert!(h.starts_with("POST /api/show "));assert_eq!(serde_json::from_slice::<serde_json::Value>(&b).unwrap(),json!({"model":"qwen3-vl:2b-instruct"}));reply(tcp,"200 OK","",r#"{"capabilities":["vision"]}"#).await;
        let (tcp,_)=listener.accept().await.unwrap();let (tcp,h,b)=read_request(tcp).await;assert!(h.starts_with("POST /inference "));assert!(h.to_ascii_lowercase().contains("multipart/form-data;"));let body=String::from_utf8_lossy(&b);for field in ["command.wav","response_format","temperature","language","translate","audio/wav"]{assert!(body.contains(field),"missing {field}");}reply(tcp,"200 OK","",r#"{"text":" Hello. "}"#).await;
        let (tcp,_)=listener.accept().await.unwrap();let (tcp,h,_)=read_request(tcp).await;assert!(h.starts_with("GET /health "));reply(tcp,"302 Found",&format!("Location: http://{destination}/health\r\n"),"").await;
    });
    let http=LocalHttp::new(json!({"OPENSKY_STUDIO_PORT":p,"OPENSKY_OLLAMA_PORT":p,"OPENSKY_WHISPER_PORT":p})).unwrap();
    assert_eq!(http.studio_model().await.unwrap(),"Qwen 4+test");
    assert!(http.verify_ollama("remote-cloud").await.is_err()); // rejected before any request
    http.verify_ollama("qwen3-vl:2b-instruct").await.unwrap();
    assert_eq!(http.transcribe("data:audio/wav;base64,YWJj","en").await.unwrap(),json!("Hello"));
    assert!(http.ready("whisper").await.is_err());server.await.unwrap();
    assert!(timeout(Duration::from_millis(100),redirect_target.accept()).await.is_err(),"redirect unexpectedly followed");
 }).await.unwrap();
}

#[tokio::test(flavor="current_thread")]
async fn response_limits_apply_to_chunked_body_and_wav_before_io(){
 timeout(Duration::from_secs(10),async{
    let listener=TcpListener::bind("127.0.0.1:0").await.unwrap();let port=listener.local_addr().unwrap().port().to_string();
    let server=tokio::spawn(async move{
        let (tcp,_)=listener.accept().await.unwrap();let (mut tcp,_,_)=read_request(tcp).await;
        tcp.write_all(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n").await.unwrap();
        let data=vec![b' ';64*1024];for _ in 0..65{if tcp.write_all(b"10000\r\n").await.is_err(){break;}if tcp.write_all(&data).await.is_err(){break;}if tcp.write_all(b"\r\n").await.is_err(){break;}}let _=tcp.write_all(b"0\r\n\r\n").await;
    });
    let http=LocalHttp::new(json!({"OPENSKY_STUDIO_PORT":port,"OPENSKY_WHISPER_PORT":port})).unwrap();
    assert!(http.transcribe(&format!("data:audio/wav;base64,{}","A".repeat(6*1024*1024)),"en").await.is_err());
    assert_eq!(http.transcribe("data:audio/wav;base64,YWJj","en").await.unwrap_err(),"Local response exceeds byte limit");server.await.unwrap();
 }).await.unwrap();
}
