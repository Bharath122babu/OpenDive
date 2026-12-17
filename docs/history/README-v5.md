> Archived engineering record. This document describes a prior development checkpoint, not the current product documentation. Commands and repository paths in the historical text refer to the original checkout.

# Opensky → Rust — checkpoint 5

**Incomplete, uncompiled port. Not a standalone desktop app.** The reference is the uploaded Opensky 0.6.3, not OpenAI's proprietary implementation. This iteration moves beyond offline session simulation by adding actual asynchronous HTTP and WebSocket code. No caller has been switched and no verified Rust gate is claimed.

## New implementation

- `rust/app/src/minicpm.rs`: MiniCPM session logic, full-duplex handshake, caption-only behavior, PCM16-to-float32 conversion, one-second batching, capture generation IDs, cancellation and backlog checks. The actual transport uses this same session implementation, so differential tests exercise production logic rather than a separate Rust simulator.
- `rust/app/src/minicpm_transport.rs`: loopback-only WebSocket transport with bounded message sizes, handshake/session timeouts and a host channel for microphone blocks, approved screenshots and captions. No desktop automation is performed by this provider.
- `rust/app/src/local_http.rs`: actual asynchronous HTTP discovery and model checks for Studio/Ollama, health requests, local setup selection, and multipart Whisper transcription. Reuses the existing service policy. No redirects, credentials, proxies or hosted fallback.
- `rust/app/src/ocr_mask.rs`: original summed-area-table BGRA masking algorithm. OCR recognition, exact engine/model and worker lifecycle are not yet ported.
- `rust/app/tests/v5_parity.rs`: Rust test suite consuming exact original MiniCPM traces and OCR bitmaps.
- `rust/app/tests/minicpm_loopback.rs` and `local_http_loopback.rs`: real local socket tests, scripted server, no model account or native device needed. These Rust tests are prepared but not executed here.

## Measured checks

| Check | Result |
|---|---:|
| Existing original-side fixture replay after source hash checks | 4,430/4,430 |
| New MiniCPM scenario fixture replay on original | 20/20 (128 event snapshots) |
| New OCR bitmap fixture replay on original | 40/40 |
| Original local-provider test suite | 9/9 |
| Existing independent Python realtime simulator | 224/224 (2,935 snapshots) |
| Existing planted Python simulator defects detected | 5/5 |
| Rust compilation / Rust parity tests / live loopback integration tests | **Blocked: Cargo/rustc absent** |
| Official Rust Anything CLI gate and desktop lift | **Not passed** |

Read [V5 validation details](../../rust/app/evidence/V5-REPORT.md) and [source inventory](../../rust/SOURCE_INVENTORY.md). Earlier checkpoints and evidence are retained.

## Reproduce

From `rust/app`, using the extracted original Opensky checkout (Node 22+):

```sh
node tools/verify-original.cjs /path/to/opensky-main
node tools/v5-oracle.cjs /path/to/opensky-main --verify
python simulation/check.py
```

With Rust/Cargo installed:

```sh
cargo check --all-targets --all-features
cargo test --all-targets --all-features
cargo test --features live-minicpm --test minicpm_loopback --test local_http_loopback
cargo build --release --bin opensky-core
node tools/replay-binary.cjs target/release/opensky-core
```

Use `.exe` on Windows. `tools/gate.sh` runs the custom gate (not the official Rust Anything CLI). The root CI workflow has been updated to check all features on three platforms, but it has not run here. The `opensky-core` binary is still an inert JSONL contract runner, not the GUI.

## Actual remaining work

OpenAI Live and Gemini live transport, Codex subscription, native desktop host and safety guards, screen/audio capture, UI/settings/tray, IPC, secure key storage, OCR recognition, installer/updater, complete differential testing and runtime cutover remain open. The original stays authoritative until its callers can be switched without behavior differences. No known-difference waivers are approved. See `rust/MAP.md`, `rust/DECISIONS.md`, and the supplied Rust Anything instructions for the per-unit procedure.
