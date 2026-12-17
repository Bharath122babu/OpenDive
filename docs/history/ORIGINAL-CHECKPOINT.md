> Archived engineering record. This document describes a prior development checkpoint, not the current product documentation. Commands and repository paths in the historical text refer to the original checkout.

# OpenDive — Rust migration checkpoint

**Source archive, not a release binary.** OpenDive is the name of this hardened fork of the supplied Opensky 0.6.3 migration. It is not a complete clone of the proprietary Skydive application and is not yet a complete replacement for Opensky. Rust/Cargo were unavailable when this package was produced. All Rust changes are uncompiled; no production readiness or performance claim is made.

## What changed

- Immutable compiled command patterns and normalized multilingual lookup indexes.
- Reusable PCM callback, speech ring buffer, MiniCPM sample buffer and OCR workspace.
- Bounded loopback HTTP JSON and WAV processing; single bounded MiniCPM writer with byte-budget permits and nonblocking event publication.
- Separate historical and hardened realtime replays: stale frame failures are ignored in the hardened mode and old callback slots are pruned. Historical fixtures retain the original behavior.
- Replay-only mock storage and sensitive diagnostic traces excluded from default runtime builds.
- Typed local provider settings with bounded reads and atomic replacement; no credentials in this file. Streaming SHA-512 update-asset integrity helper; no automatic update installation.
- User-facing **`opendive`** CLI for command preview, local model discovery, explicit WAV transcription, and settings. The existing Rust JSONL oracle is separate.
- New Rust regression tests, actual release-mode benchmark example, cross-platform development CI, and original-source migration evidence.

## Build and test

From `rust/app`, on a machine with Rust/Cargo, Node.js 22+ and Python 3:

```sh
cargo generate-lockfile
# Review and retain Cargo.lock. No lockfile could be generated here.
cargo check --locked --all-targets --all-features
cargo test --locked --all-targets --all-features
cargo build --locked --release --all-features --bins
```

`cargo run --locked --release --features live-minicpm --bin opendive -- --help` shows the user-facing CLI. On Windows the release executable is `target/release/opendive.exe`; on Unix it is `target/release/opendive`. This is the intended build path, not a verified executable. Examples:

```sh
cargo run --locked --features live-minicpm --bin opendive -- preview en "scroll down"
cargo run --locked --features live-minicpm --bin opendive -- discover ollama
cargo run --locked --features live-minicpm --bin opendive -- transcribe en sample.wav
cargo run --locked --features live-minicpm --bin opendive -- config set settings.json ollama en qwen3-vl:2b-instruct
cargo run --locked --features live-minicpm --bin opendive -- config show settings.json
```

Discovery and transcription need a compatible service already running on the configured loopback endpoint. The CLI performs no automatic screen/microphone capture, mouse/keyboard actions, or remote AI requests. `preview` prints an action plan only. Settings paths are user-selected; no secret is stored. Original cloud providers are not connected to this entrypoint.

## Reproducibility and measurement

```sh
node tools/verify-original.cjs /path/to/opensky-main
node tools/v5-oracle.cjs /path/to/opensky-main --verify
python simulation/check.py
bash tools/gate.sh
cargo run --locked --release --example benchmark
```

`tools/gate.sh` requires a lockfile and checks the compiled oracle; it is not the official Rust Anything gate. Use the supplied `tools/official-unit.sh` procedure for the actual per-unit Rust Anything process. The benchmark is synthetic CPU timing, not an end-to-end task benchmark. No results have been fabricated.

## Actual validation

Fresh original-side checks: 4,430 original recorded cases; 20 MiniCPM scenarios (128 snapshots); 40 OCR bitmaps; independent Python model 224/224 scenarios, 2,935 snapshots; five mutation categories detected. These are not tests of the Rust changes. Compiler, Rust tests, loopback tests, CI, performance benchmark, official gate and native end-to-end verification remain unexecuted.

Read [audit closure matrix](../../rust/app/evidence/OPENDIVE-REPORT.md), [actual execution log](../../rust/app/evidence/OPENDIVE-verification.log), and [source inventory](../../rust/SOURCE_INVENTORY.md). Prior reports and the MIT license are retained. No original file is marked fully verified. Missing critical pieces: original native GUI/capture/input/permission enforcement, live OpenAI/Gemini/Codex and other providers, real OS credential storage, OCR recognition, installer/updater, completed native runtime and all gates.
