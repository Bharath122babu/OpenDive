# Checkpoint 3 handoff

Original archives and source hashes remain unchanged. The original application is Opensky 0.6.3; the supplied verifier is Rust Anything 6.1.0. See evidence/input-archives.sha256 under app for input archive hashes.

## Verified here

- Recorded 1,050 new cases directly from original JS functions or original classes with scripted dependencies. All new recordings were evaluated twice and stable.
- Replayed all 4,206 stored queries against the original after checking every original app file's SHA-256. All matched.
- Generated 18 typed adapters and directly ran the 3,980 synchronous cases through them on Node 22. All matched. The 226 async cases use the separate harness.
- Selected original Node tests: 115 passed with test-only WebSocket preload that refuses real socket construction. Ordinary run: 26 passed and 10 files failed to import `ws`. No actual socket/network-provider integration was tested.
- Python adapter syntax, JS syntax, shell syntax checked. Compiler and official CLI remain unavailable. The download attempts failed at DNS. Neither Rust tests nor official gates ran; no Cargo.lock generated.

## Next work

Run the custom Cargo gate, fix all compiler/test differences without editing golden outcomes, then use the official Rust Anything workflow with actual generated bridges. Investigate any errors, unexpected generated signatures, Unicode/string/locale differences, protocol error variants and numeric canonicalization. The new Rust code does not implement the DOM, actual credential storage, HTTP, WebSockets, native action execution or full local vision ask loop. `chat_protocol.rs` is a scripted trace, not an async live provider implementation. No claim of passing native end-to-end integration. Before a real release, test user takeover/stop controls, permissions, credentials, screenshot privacy and cancellation on every supported operating system.
