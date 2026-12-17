> Archived engineering record. This document describes a prior development checkpoint, not the current product documentation. Commands and repository paths in the historical text refer to the original checkout.

# Opensky → Rust — migration checkpoint 3

**Uncompiled migration, not a finished desktop application.** The original Opensky 0.6.3 remains the executable reference. This checkpoint implements additional Rust logic and builds a reproducible source-to-source verification workflow; it does not claim parity. The included Rust Anything 6.1.0 procedure is used as the reference, but the official executable could not run here.

## Changes since checkpoint 2

- Provider configuration: save/read policies, environment-key precedence, custom URL binding, provider key validation, removal, and rejection of insecure credential storage. The actual system key store is not connected. The replay mock is not encryption.
- English/Korean localization (191 original dictionary entries), text substitution, and overlay label geometry.
- OpenRouter and Vercel model catalog filters and options; locale collation is limited to tested common ASCII identifiers.
- Local-service metadata/health checks, cloud-model exclusion, transcript cleanup, and vision point/request/response validation.
- Platform permission decisions and simulated microphone permission callbacks.
- Chat Completions request/response turn traces: scripted frames, provider responses, tool validations, history, errors, cancellation, and 20-step bound. These are inert traces, not a live AI or desktop executor.
- Source inventory, per-unit original adapters, original hash validation, cross-platform CI and local parity tests.

## Verification evidence

| Check | Result |
|---|---:|
| Original recordings from checkpoint 2 | 3,156 |
| New synchronous original cases | 824 |
| New scripted-effect cases | 226 |
| Total recorded queries | 4,206 |
| Original-side replay against matching source hashes | 4,206/4,206 |
| Original typed adapter replay | 3,980/3,980 (18 adapters) |
| Selected original Node tests using dependency-injected sockets/offline preload | 115/115 |
| Rust compilation and differential replay | BLOCKED: cargo/rustc absent |
| Official Rust Anything gate | BLOCKED: executable absent |
| Desktop integration and native end-to-end verification | Not implemented/tested |

The regular Node test attempt could not load ten test files because the `ws` dependency was absent. A separate run used a test-only preload that throws if a real WebSocket is instantiated. That run passed 115 original tests. It does not validate real networking. The recorded case counts are not passing Rust tests. No production credentials or actual screen/audio captures were used by the new recording harness. See `rust/app/evidence/` for logs.

## Run on a machine with Rust and Node 22+

From `rust/app`:

```sh
cargo check --all-targets
cargo test --all-targets
cargo build --release --bin opensky-core
```

On Linux/macOS/WSL, run `bash tools/gate.sh`. On Windows, run `node tools/replay-binary.cjs target/release/opensky-core.exe` after the Cargo commands. The executable is a JSONL contract runner, not a GUI. The included GitHub Actions workflow runs these commands on three operating systems when the project is placed in a repository. It has not been run here. No Cargo.lock could be generated without Cargo.

To confirm the original recordings against the supplied original checkout:

```sh
node tools/verify-original.cjs /path/to/opensky-main
```

This checks source hashes before replaying all 4,206 cases against JavaScript. It is independent of Rust compilation and does not pass the Rust gate.

## Official Rust Anything procedure

Use a fresh disposable checkout of the exact Opensky source. The supplied Rust Anything archive declares `rust-version = "1.97"`; use a compatible toolchain. Build/install that exact verifier from its extracted repository:

```sh
cargo install --path . --locked
```

Then from this project's `rust/app` directory:

```sh
bash tools/official-unit.sh /path/to/disposable/opensky-main gateway
```

The driver invokes doctor, analyze, rules, bridge, record, cases, build, diff, gate, confidence. Repeat for the 18 named units in `rust/MAP.md`. The 226 asynchronous effect cases are handled by the separate custom differential harness, not the generated official synchronous bridges. The CLI stages are untested; inspect actual generated signatures and gate reports. Do not lower gates or approve exceptions simply to make a result green. No original caller has been switched. Full desktop lift cannot be inferred from adapter gates.

## Remaining gaps

See `rust/SOURCE_INVENTORY.md` for all 38 original source files and exact gaps. No complete native GUI, OS input/capture/permission integration, real credential store, live WebSocket or HTTP transport, full Codex/local model lifecycle, audio-device layer, OCR engine, updater installation or packaging has been built. These require further implementation and real platform tests. The source has not been compiler-checked, and source review alone cannot establish that it is correct. This is an expanded, reproducible migration checkpoint, not a completed product.
