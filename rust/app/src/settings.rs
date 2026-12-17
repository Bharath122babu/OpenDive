//! A typed local settings boundary for the OpenDive entry point. It does not
//! import old Electron credential blobs or persist any provider credentials.
use serde::{Deserialize,Serialize};
use std::{fs::File,io::{Read,Write},path::Path};
const MAX_SETTINGS:u64=64*1024;
#[derive(Debug,Clone,Copy,PartialEq,Eq,Serialize,Deserialize)]
#[serde(rename_all="lowercase")]
pub enum LocalProvider {Ollama,Studio,Minicpm}
impl LocalProvider {pub fn id(self)->&'static str{match self{Self::Ollama=>"ollama",Self::Studio=>"studio",Self::Minicpm=>"minicpm"}}}
#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Settings {pub provider:LocalProvider,pub language:String,pub model:String}
impl Default for Settings {fn default()->Self{Self{provider:LocalProvider::Ollama,language:"auto".into(),model:"qwen3-vl:2b-instruct".into()}}}
#[derive(Debug)]
pub enum Error {Io(std::io::Error),Format(serde_json::Error),Invalid(&'static str),TooLarge}
impl std::fmt::Display for Error{fn fmt(&self,f:&mut std::fmt::Formatter<'_>)->std::fmt::Result{match self{Self::Io(_)=>f.write_str("Settings I/O failed"),Self::Format(_)=>f.write_str("Invalid settings JSON"),Self::Invalid(s)=>f.write_str(s),Self::TooLarge=>f.write_str("Settings exceed byte limit")}}}
impl std::error::Error for Error{}
impl From<std::io::Error> for Error{fn from(e:std::io::Error)->Self{Self::Io(e)}}
impl From<serde_json::Error> for Error{fn from(e:serde_json::Error)->Self{Self::Format(e)}}
impl Settings {
    pub fn validate(&self)->Result<(),Error>{
        if self.language.len()>32||crate::languages::language_code(&self.language)!=self.language{return Err(Error::Invalid("Invalid language code"));}
        let value=serde_json::Value::String(self.model.clone());
        let valid=match self.provider{LocalProvider::Ollama=>crate::local_services::local_model(&value),LocalProvider::Studio=>crate::local_services::studio_id(&value),LocalProvider::Minicpm=>self.model=="MiniCPM-o 4.5"};
        if !valid{return Err(Error::Invalid("Invalid local model"));} Ok(())
    }
    pub fn load(path:&Path)->Result<Self,Error>{
        let file=File::open(path)?;
        let mut bytes=Vec::new();file.take(MAX_SETTINGS+1).read_to_end(&mut bytes)?;
        if bytes.len() as u64>MAX_SETTINGS{return Err(Error::TooLarge);}
        let value:Self=serde_json::from_slice(&bytes)?;value.validate()?;Ok(value)
    }
    /// Replace only after the new file is fully written and synced. The caller
    /// chooses a private application directory. Concurrent writers are not merged.
    pub fn save(&self,path:&Path)->Result<(),Error>{
        self.validate()?;
        let parent=path.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or_else(||Path::new("."));
        let bytes=serde_json::to_vec_pretty(self)?;
        if bytes.len() as u64>MAX_SETTINGS{return Err(Error::TooLarge);}
        let mut file=tempfile::NamedTempFile::new_in(parent)?;file.write_all(&bytes)?;file.as_file().sync_all()?;
        file.persist(path).map_err(|e|Error::Io(e.error))?;
        #[cfg(unix)] File::open(parent)?.sync_all()?;
        Ok(())
    }
}
