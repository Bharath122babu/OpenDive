# Checkpoint 5 validation and unresolved differences

## Executed

- `node tools/verify-original.cjs /mnt/data/work/opensky-main`: verified every original application file hash; replayed all 4,430 existing cases, matching stored expected values.
- `node tools/v5-oracle.cjs /mnt/data/work/opensky-main`: generated new golden recordings directly from the original MiniCPM class with fake socket, controlled callbacks and timer, plus the original `mask` function in an isolated VM.
- Repeated with `--verify`: all 20 MiniCPM session recordings (128 ordered snapshots) and 40 pixel fixtures matched byte-for-byte.
- `node -r ./tools/no-live-websocket.cjs --test /mnt/data/work/opensky-main/test/local.test.js`: 9/9 original local tests passed.
- `python simulation/check.py`: existing 224 Python model scenarios, 2,935 snapshots and all five mutation checks passed again. This is not the Rust application.
- `bash tools/gate.sh`: exits 2, `BLOCKED: cargo missing`. `rustc` and `rust-anything` are also absent; the Rust toolchain download host cannot be resolved here.

## Prepared, not executed

`tests/v5_parity.rs` compares actual `Session` and `ocr_mask::mask` output against new fixtures. `tests/minicpm_loopback.rs` runs the actual Rust transport against a local HTTP/WebSocket server. `tests/local_http_loopback.rs` checks live request paths, body, multipart, model refusal and redirect refusal. No Rust pass count is available.

## Module mapping

- `app/minicpm.js` constructor/voiceReady/audio/send/ask/interrupt/close/fail → `minicpm.rs` (session logic) and `minicpm_transport.rs` (I/O). Host callbacks become channels; the original UI has not been wired to them.
- `app/local-services.js` endpoint/localModel/studioId → retained `local_services.rs`; policy and transcript helpers → retained `service_protocol.rs`; actual get/studioModel/verifyOllama/ready/discover/localSetup/whisperReady/transcribe → `local_http.rs`.
- `app/label-worker.js` mask → `ocr_mask.rs`. `locate` (OCR engine loading and word extraction) and worker lifecycle remain unported.

## Known risks and unapproved differences

1. MiniCPM transport uses flush-on-send and a two-second write deadline rather than the Node socket's exact bufferedAmount scheduling; reducer preserves the recorded 512 KiB threshold. Live saturation timing has not been verified. Bounded channel output and transport shutdown are proposed fail-closed behavior.
2. Startup failures are normalized to an Error event followed by Closed in the host API rather than a rejected JS voiceReady promise. A host adapter must preserve the original caller-facing semantics before cutover.
3. Malformed WAV data URLs are rejected strictly; Node Buffer base64 decoding accepts some malformed inputs. Exact reqwest vs fetch error/abort semantics remain open. Dropping the future is the cancellation mechanism for the Rust HTTP interface; integration with UI cancel is not implemented.
4. UTF-16 caption slicing uses lossy conversion for isolated surrogate units. Ordinary captions are covered; malformed Unicode behavior is not.
5. OCR input validation rejects zero/oversized/malformed bitmaps; the original worker's caller bounds valid image dimensions. Recognition and timeout parity are not established.
6. Rust dependency versions are selected provisionally. Cargo.lock has not been generated. No compile, security audit, latency benchmark, live model test or native OS test has run. No known difference has been accepted by the user.
7. There is no native desktop application entrypoint; the contract runner cannot replace Opensky. The prior 4,430 case fixtures remain unmodified.

## Gate conditions

Run the all-features compilation and tests, address every mismatch against the original fixture (do not rewrite expected values), run official per-unit Rust Anything build/diff/gate where applicable, then add host-side tests and only switch the corresponding caller after review. Keep the original behavior as the authority and explicitly review any proposed difference.
