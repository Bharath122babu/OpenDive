> Archived engineering record. This document describes a prior development checkpoint, not the current product documentation. Commands and repository paths in the historical text refer to the original checkout.

> Historical baseline: see COMPARATIVE-AUDIT.md for this revision and retest evidence.

# Audit closure and remaining work

Compared against the supplied source inventory and F01–F18 findings. Status below applies to the new bridge, not to verified Rust parity. The original Rust inventory has 18 partial, 6 draft, 13 open, 1 data, zero verified; these counts are unchanged.

| Finding | Bridge work / evidence | Remaining |
|---|---|---|
| F01 runtime | GUI, text, screen, local/OCR/HTTP planning, single approved action; native X11 click smoke | Full original UI parity, automated task orchestration, all OS gates |
| F02 build | Python source unit and native smoke ran | Cargo, rustc, lockfile, official parity, binaries, packaging, dependency lock |
| F03 stale events | generation rejection, cancellation tests | Actual native realtime OpenAI protocol |
| F04 transport | one worker, pooled HTTP, no retries, bounded body | WebSocket streaming, priority cancellation |
| F05 backpressure | one request, byte caps, bounded UI queue | existing Rust MiniCPM inbound transport not changed |
| F06 bounded HTTP/WAV | actual loopback tests, WAV validation | live Whisper server and malformed-input fuzzing |
| F07 state | single pending proposal, expiry, cancellation | original native streaming parity |
| F08 privacy | no stored API keys/media, explicit screen confirmation, HTTPS | system keychain, threat audit, native permission onboarding |
| F09 native guard | foreground and full pixel digest checks, one approval, fail-safe, X11 smoke | race-free OS integration, Windows/macOS/Wayland, global stop and takeover |
| F10 providers | 3 real HTTP wire adapters tested against loopback mocks, local service templates | real vendor calls, native Ollama protocol, Codex, realtime Gemini/OpenAI, MiniCPM integration |
| F11 parser | exact local subset, zero calls, measured | multilingual original parity and Rust benchmark |
| F12 speech | explicit bounded record/transcribe source, loopback test | mic hardware, VAD, streaming, Rust compilation |
| F13 MiniCPM | original source kept | actual end-to-end native stream, profiling |
| F14 OCR | actual Tesseract exact-label test, local no API | original mask parity, multilingual OCR, worker process memory ceiling |
| F15 history | no unbounded history, bounded payload and response | multi-turn context and live provider protocol verification |
| F16 types | immutable frame/action/proposal and strict validation; config validation | broader original parity and error model |
| F17 updates | no unsafe automatic update added | signed installer/update manifest and lifecycle |
| F18 settings | typed nonsecret provider config, environment keys | GUI settings, OS keychain, original migration and locking |

Additional prior audit gaps: bar UI and preview annotation exist in the bridge; true transparent desktop overlay, tray, global shortcut, original internationalized settings, native permission dialog, full app launching/region copy/record/keyboard shortcuts, app discovery/model catalogs, persistent voice and continuous video remain open. No full autonomous agent is implemented. Any compatible model must reliably return the strict single-action format; APIs with other protocols require an adapter. Screen capture is tested on a disposable X11 server only. User approval is not equivalent to a production safety system.

## Actual evidence

- `evidence/desktop-tests.log`: 26 tests passed (core behavior, actual local HTTP mocks for the three dialects, cost accounting, bounds, transcription wire test).
- `evidence/native-smoke.log`: disposable X11 screen capture, foreground detection, approved click on test widget, duplicate and changed-screen rejection, GUI startup/stop.
- `evidence/ocr-smoke.log`: real Tesseract recognition and absent label rejection.
- `evidence/benchmark.json`: synthetic local CPU benchmark, not end-to-end latency. Adaptive compression reduces bytes on this sample versus initial JPEG but adds encoding work; actual vision token costs are provider-specific.
- `evidence/legacy-simulation.log`: 224/224 legacy Python scenarios, 2935 snapshots and five mutation categories. This is not a Rust test.

Environment: Python 3.13.5, Pillow 12.3.0, requests 2.32.5, PyAutoGUI 0.9.54, Linux isolated Xvfb. Rust toolchain missing and static.rust-lang.org DNS failed. No remote credentials, OS-specific hardware tests or cost invoices available. No full completion or speed superiority claim is justified.

Protocol references used during implementation: OpenAI Chat Completions and image input docs (developers.openai.com/api/docs/guides/images-vision); Anthropic Messages and vision docs (platform.claude.com/docs/en/build-with-claude/working-with-messages); Gemini image understanding and generateContent docs (docs.cloud.google.com/gemini/platform/models/capabilities/image-understanding). These describe API shapes; mock tests do not prove current compatibility with every model.
