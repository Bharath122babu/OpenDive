# Opensky Rust migration core

See the archive root README and `../MAP.md`. This crate is not a final desktop app; it has not been compiler-checked here. `opensky-core` parses JSON lines and computes recorded contracts, never performing actual desktop actions or live I/O. Run `cargo test --all-targets`, then build and replay via `tools/gate.sh` (POSIX) or the commands in the archive README. Do not treat an original-side recording match as Rust parity.
