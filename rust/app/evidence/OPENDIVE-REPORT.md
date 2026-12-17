# OpenDive — implementation and audit closure

Scope: actual source edits to V5, with original behavior kept as the oracle. Reference: Software Engineering Mindbook, expanded edition, and V5 audit (included as `V5-AUDIT.md`). This iteration is a development checkpoint, not a fully closed audit. All Rust changes are **uncompiled**. “Implemented” below means source exists, not a passed gate.

| Finding | Work completed in source | Remaining closure condition |
|---|---|---|
| F01 critical | Separate user-facing `opendive` CLI linked to actual parser, local HTTP, typed settings; original replay binary remains test-only | Native GUI, screen/audio capture, input, complete callers, end-to-end desktop still missing |
| F02 critical | Declared provisional Rust minimum, all-features locked build/test gate, 3-OS CI, candidate lock generation and development artifact upload | No Cargo.lock, no successful compiler/gate; CI inputs and dependency audit require review |
| F03 high | `trace_hardened` rejects stale failed frame completions before affecting the new turn; regression tests compare baseline and hardened | Offline only; integrate into actual OpenAI live client, compile and test |
| F04 high | Single supervised split WebSocket writer, event `try_send`, write deadlines and abort-on-drop; actor can read/control while sending | Live transport tests, interruption during stall, separate priority cancel channel and native caller tests |
| F05 high | Semaphore byte budget covering queued/in-flight serialized messages (1 MiB), queue of four, frame cap before serialization, real backlog passed to reducer | Caller-controlled inbound channel still needs byte admission; original timing and limits not proven |
| F06 high | Incremental JSON cap, WAV data URL length and decoded size checks, original loopback/no-proxy/no-redirect policies retained | Compile and run new loopback tests; compare precise malformed-input differences |
| F07 high | Hardened replay keeps monotonic IDs, prunes completed/stale slots, 16 frame/32 action cap | Actual provider runtime still absent; replay snapshots intentionally retain full synthetic trace |
| F08 high | Replay mock store and raw trace paths are opt-in; local CLI stores no secrets | Native OS secret store, cloud request redaction, credential migration and security audit |
| F09 high | CLI previews only, no unguarded native effects enabled | Complete native permission checks, user takeover, coordinate/foreground checks and action safety tests |
| F10 high | Real MiniCPM session still shared by tests and live writer; replay modules feature-isolated | Other providers, authoritative live session orchestration and full runtime integration absent |
| F11 medium | Immutable precompiled regex map and pre-normalized phrase index preserve existing Rust row/kind precedence | Original differential test + microbenchmark |
| F12 medium | Borrowed PCM callback, speech byte ring, two-slice WAV assembly removes intermediate concat | Compile, exact byte tests, actual allocation and latency measurement |
| F13 medium | Reuse two alternating sample buffers in MiniCPM; protocol float32/Base64 unchanged | Measure; float32 conversion and Base64 still allocate |
| F14 medium | Reusable OCR summed-area and grayscale workspace with border reset; compatibility function retained | Integrate real OCR worker, compile, exact fixture tests, profile |
| F15 medium | Raw Chat Completions replay gated behind test feature | Live Chat Completions not implemented; production history/diagnostic limits still required |
| F16 medium | Typed local `Settings`, `LocalProvider`, settings errors, bounded transport types | Broader validated domain model and structured provider errors still incomplete |
| F17 medium | Streaming SHA-512 digest/size verifier; no automatic installation | Signed manifest trust, download/installer/lifecycle, platform tests |
| F18 medium | Typed nonsecret settings and temporary-file replacement with sync, integrated into CLI | Real OS key storage, original config migration, multi-writer handling and native integration |

## Implementation details and tradeoffs

- Retain a modular monolith and avoid unrelated infrastructure. Protocol-specific values still use JSON where necessary. Some legacy code remains dynamic; not a full type-system refactor.
- The original `realtime_sim` operation intentionally retains historical behavior including a known race. `realtime_hardened` is separately selectable and is a proposed bug fix, not original parity. Unknown old callback IDs are ignored in hardened mode; new unknown IDs remain errors. Trace length remains capped at 10,000 events. No native OpenAI provider has been implemented.
- Media limits (4 MiB JSON/WAV, 1 MiB outgoing MiniCPM) are provisional. They deliberately reject oversized/malformed inputs and alter overload timing. The semaphore counts serialized byte lengths, not all temporary allocation or caller queue memory. The transport does not guarantee delivery of a final event if the receiver is full; channel closure is a terminal signal. A close request already queued behind a long producer backlog may still wait; host-level priority cancellation remains required. The 500 ms graceful close budget is not a benchmark result. Original captions never trigger desktop actions.
- Local settings are deliberately nonsecret; no mock encryption used in native CLI. Atomic replacement is not a multi-writer transaction, and filesystem crash durability requires platform testing. Directory sync may fail after a replacement on some filesystems. SHA-512 equality detects corruption relative to an independently trusted digest, not malicious substitution of an unsigned manifest.
- Reusable buffers retain capacity (trade RAM for less allocation). The compatibility `mask` still allocates a new workspace each call; real OCR host must retain a workspace. PCM owned API still returns allocated buffers; immediate consumers can choose the callback. No claim that these changes improve measured end-to-end latency.

## Executed and not executed

Fresh `OPENDIVE-verification.log`: all 4,430 stored original cases matched their JavaScript source; original source hashes verified; all 20 MiniCPM recordings/128 snapshots and 40 bitmap fixtures replayed; legacy independent Python simulation 224/224, 2,935 snapshots, 5/5 mutation categories. Original fixtures were byte-compared against V5 and unchanged. These validate the baseline, not the modified Rust implementation.

Prepared tests exercise actual modified Rust paths: `hardening.rs`, `opendive_cli.rs`, extended local HTTP tests, writer admission tests, existing original fixture replays. `examples/benchmark.rs` is runnable after compilation. Neither compiled tests nor benchmark nor CI ran here. `cargo`, `rustc`, `rust-anything` missing; rust-lang download host DNS lookup failed; custom gate exits 2. No lockfile or release binary. Source inventory status remains 18 partial, 6 draft, 13 open, 1 data, zero verified. Do not promote the package or claim a complete port.
