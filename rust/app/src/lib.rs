pub mod commands;
pub mod guard;
pub mod gateway;
pub mod languages;
pub mod local_services;
pub mod pointing;
pub mod speech;
pub mod updates;
pub mod linux;
pub mod providers;
pub mod visibility;
pub mod gemini_wire;
pub mod audio;
#[cfg(feature = "replay-tools")]
pub mod replay;
pub mod i18n;
pub mod overlay;
pub mod catalog;
pub mod service_protocol;
#[cfg(feature = "replay-tools")]
pub mod chat_protocol;
pub mod permissions;
pub mod local_vision;

#[cfg(feature = "replay-tools")]
pub mod realtime_sim;

pub mod minicpm;
pub mod ocr_mask;
#[cfg(feature = "live-minicpm")]
pub mod minicpm_transport;

#[cfg(feature = "live-minicpm")]
pub mod local_http;
pub mod settings;
