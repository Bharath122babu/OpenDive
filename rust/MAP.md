# Migration order and gate status

All entries below are **ungated**. Do not switch original callers until real build, diff, gate and platform integration checks pass. The original remains the reference implementation.

| Unit (official adapter name) | Rust mapping | Status |
|---|---|---|
| gateway | gateway.rs | Draft |
| commands | commands.rs | Draft |
| languages | languages.rs | Draft |
| pointer | guard.rs | Draft; actual pointer host absent |
| services | local_services.rs | Draft |
| pointing | pointing.rs | Draft; OCR worker absent |
| speech | speech.rs, audio.rs | Draft; native audio/recognizer absent |
| linux | linux.rs | Draft; native OS dispatcher absent |
| updates | updates.rs | Draft; download/install absent |
| providers | providers.rs | Draft |
| visibility | visibility.rs | Draft |
| gemini-wire | gemini_wire.rs | Draft; live session absent |
| i18n | i18n.rs | New draft; DOM absent |
| overlay | overlay.rs | New draft; actual renderer absent |
| catalog | catalog.rs | New draft; tested ASCII collation only |
| config | providers.rs | New draft; OS key store absent |
| permission-policy | permissions.rs | New draft; actual prompts absent |
| vision-marker | local_vision.rs | New draft |
| custom effect trace (not official bridge) | chat_protocol.rs, service_protocol.rs, permissions.rs, local_vision.rs, catalog.rs | New draft; scripted host only |
| OpenAI Live scripted state machine (custom, not official bridge) | realtime_sim.rs | Draft; independent model and original trace match, Rust uncompiled |
| Live transport and Gemini/Codex/MiniCPM sessions | — | Open |
| Native desktop, capture, OCR, setup, tray, audio, IPC, orchestration | — | Open |
| Packaging, signed updater, OS test harness, cutover | — | Open |

Use `SOURCE_INVENTORY.md` for the per-file mapping; no claim of line coverage. The 18 synchronous adapters are generated and original-tested, not official Rust Anything gates. The supplied verifier requires its actual CLI to establish its reports. Desktop end-to-end behavior requires a separate native host test driver.

## V5 amendments (ungated)

| Unit | New mapping | Status |
|---|---|---|
| MiniCPM | minicpm.rs + minicpm_transport.rs | Actual Rust WebSocket transport source and shared reducer; not built; host integration missing |
| Local services | local_http.rs | Actual HTTP and Whisper multipart source; not built; cancellation/host parity missing |
| OCR preprocessing | ocr_mask.rs | Algorithm translated; pixel oracle captured; OCR engine/worker open |

V5 tests compare the actual new reducer and mask against original fixtures, and exercise the live transport using a mock loopback server. None of these Rust tests have executed. The other providers/native desktop remain open. See `app/evidence/V5-REPORT.md`.
