# Original application source inventory — OpenDive

Original 0.6.3 source counts and SHA-256 hashes are retained. **Every Rust mapping remains uncompiled and ungated.** `partial` and `draft` are not completion states.

| Original | Lines | Status | Rust mapping / missing behavior |
|---|---:|---|---|
| `app/audio.js` | 19 | partial | audio.rs: PCM packing; native stream/renderer bridge unported |
| `app/bar.html` | 317 | open | desktop floating bar design and layout |
| `app/bar.js` | 256 | open | renderer state, microphone/audio device and capture UI |
| `app/chat-completions.js` | 158 | partial | chat_protocol.rs: typed/direct-audio ask request and response traces, history, limit, cancellation; live HTTP, speech orchestration and actual action host open |
| `app/codex.js` | 403 | open | subscription subprocess and protocol |
| `app/commands.js` | 193 | partial | commands.rs: local, validate, LocalCommands; schema captured; platform app tables not integrated |
| `app/gateway-url.js` | 32 | draft | gateway.rs: normalize_base_url; URL edge cases unverified |
| `app/gemini-wire.js` | 182 | draft | gemini_wire.rs: pure wire codecs, with input domain gaps; no live WebSocket |
| `app/gemini.js` | 479 | open | live session lifecycle and cancellation |
| `app/i18n.js` | 309 | partial | i18n.rs: locale selection, translation and 191-entry dictionary; DOM/UI walk open |
| `app/input-guard.js` | 77 | draft | guard.rs: pure guard and callback abstractions; native integration unported |
| `app/label-worker.js` | 72 | partial | ocr_mask.rs: BGRA preprocessing; original bitmap output recorded, OCR engine/model and worker timeout lifecycle still absent |
| `app/label.css` | 44 | open | overlay label styling |
| `app/label.js` | 17 | open | overlay label renderer |
| `app/languages.js` | 146 | draft | languages.rs and commands.rs: catalog captured from Node Intl, codes, instructions, phrase matching; runtime Intl not equivalent for new catalogs |
| `app/linux.js` | 202 | partial | linux.rs: chord lines 55–70; run/launch/desktop platform adapter unported |
| `app/local-services.js` | 213 | partial | local_services.rs + service_protocol.rs + local_http.rs: live loopback health, metadata, discovery, vision verification and Whisper multipart; precise JS failure/cancellation semantics and desktop integration unverified |
| `app/local-vision.js` | 239 | partial | local_vision.rs: marker validation and complete() request/reply codec; ask() loop, live transport and voice open |
| `app/main.js` | 946 | open | orchestration, capture, safety, IPC, native input, tray, lifecycle |
| `app/minicpm.js` | 162 | partial | minicpm.rs + minicpm_transport.rs: session, audio batching, PCM conversion, captions, cancellation and loopback WebSocket; native frame/audio host and exact transport timing parity open; ungated |
| `app/native.js` | 180 | open | macOS/Windows native input, pointer, key state |
| `app/openrouter.js` | 30 | partial | catalog.rs + chat_protocol.rs: catalog filtering, model options and request codec; actual HTTP and voiceReady open |
| `app/overlay.html` | 32 | open | highlight overlay view |
| `app/overlay.js` | 31 | partial | overlay.rs: measured label and mark layout; DOM/SVG, window and drawing host open |
| `app/permissions.js` | 78 | partial | permissions.rs: status policy and microphone decision trace; OS access checks and prompts open |
| `app/phrases.json` | 629 | data | fixtures/phrases.json: unchanged data |
| `app/pointing.js` | 82 | partial | pointing.rs: matchLabel lines 4–45; OCR mask in ocr_mask.rs; readLabel image decoding/worker lifecycle 47–81 unported |
| `app/preload.js` | 37 | open | IPC contracts and renderer isolation |
| `app/providers.js` | 226 | partial | providers.rs + catalog.rs: config defaults, save/read policy, key binding, injectable storage and catalog filtering; real OS encryption and complete Intl order open |
| `app/realtime.js` | 256 | partial | realtime_sim.rs: offline event/state/effect model for Live with scripted host completions and virtual clock; real WebSocket, async concurrency beyond scenario domain, and OS host absent |
| `app/setup-guide.js` | 187 | open | local setup guide renderer |
| `app/setup.js` | 785 | open | onboarding, settings, configuration UI |
| `app/shortcuts.js` | 80 | draft | commands.rs: shortcut rules and fixture keys |
| `app/speech.js` | 101 | partial | speech.rs: wave, isLoud, segmentation, cancellation token events; async recognize/transcript host and callback side effects unported |
| `app/style.css` | 537 | open | settings UI styling |
| `app/updates.js` | 270 | partial | updates.rs: version, findUpdate, verifyManifest lines 1–76; updater class lines 77–269 unported |
| `app/vercel.js` | 54 | partial | catalog.rs + chat_protocol.rs: model filters, custom endpoint and request codec; live HTTP and local Whisper transport open |
| `app/visibility.js` | 29 | draft | visibility.rs: explicit host effects; Electron window adapter unported |

Total: 38 files; 8,090 physical lines. This is not a statement of port coverage.

See `SOURCE_INVENTORY.json` for hashes, declarations and OpenDive changes. Status counts are deliberately unchanged because no compiled gates ran.
