> Archived engineering record. This document describes a prior development checkpoint, not the current product documentation. Commands and repository paths in the historical text refer to the original checkout.

# Opensky → Rust — checkpoint 4

**An uncompiled Rust migration plus a tested offline state-machine simulation. Not a finished desktop application.** Original Opensky 0.6.3 remains the executable reference. V4 targets the OpenAI Live realtime session, with step-by-step simulation of asynchronous events instead of only function-level recordings.

## What changed

- `rust/app/src/realtime_sim.rs`: Rust event/state/effect port of the realtime session, including connection queue, turn generations, streamed text, serial tool callbacks, interruption, audio preview timing and round cap. No actual desktop action, socket or audio capture is performed.
- `rust/app/simulation/`: reproducible scenario generator, independent executable Python model, simulation runner and comparison/mutation checker. The original class runs against scripted sockets, frames and actions using a virtual clock.
- `rust/app/fixtures/realtime-simulation.jsonl`: 224 original sessions and 2,935 ordered state/effect snapshots, integrated into the Rust test suite and binary replay.
- Original hash verification, CI, source inventory and migration map updated. V3 source and recorded cases retained. The obsolete nested CI workflow referencing a missing desktop feature was removed.

## Measured results

| Check | Result |
|---|---:|
| Previous original queries replayed | 4,206/4,206 |
| New original realtime scenarios replayed | 224/224 |
| All original-side queries | 4,430/4,430 |
| Independent Python simulator | 224/224 scenarios matched |
| State/effect snapshots compared | 2,935 |
| Planted simulator faults detected | 5/5 |
| Original core tests rerun | 8/8 |
| Rust compilation / test suite | BLOCKED: no Cargo or rustc |
| Official Rust Anything gate | BLOCKED: CLI absent |
| Native desktop integration / application lift | Not implemented or verified |

Read `rust/app/simulation/REPORT.md` for scope, the discovered original race, mutation details and limitations. Logs and hashes are under `rust/app/evidence/`. A matching Python model does **not** establish that Rust compiles or behaves identically.

## Run the simulation (Python 3, no dependencies)

From `rust/app`:

```sh
python simulation/check.py
python simulation/run.py --list
python simulation/run.py --name "serial two tools" --summary
python simulation/run.py --name "stale action"
```

`run.py --file scenario.json` accepts an individual scenario from `simulation/scenarios.json`. It prints ordered simulated effects; it never executes them. The verifier fails on mismatches and tests five deliberately incorrect model variants.

## Verify against original source (Node 22+)

```sh
node tools/verify-original.cjs /path/to/opensky-main
```

This compares stored expected results after verifying the original source hashes. It does not rewrite them. For intentional regeneration only, use `python simulation/generate-scenarios.py` followed by `OPENSKY_ORIGINAL=/path/to/opensky-main node tools/realtime-oracle.cjs` (POSIX shell; on Windows set the environment variable in PowerShell).

## Rust gate (on a machine with the Rust toolchain)

```sh
cargo check --all-targets
cargo test --all-targets
cargo build --release --bin opensky-core
node tools/replay-binary.cjs target/release/opensky-core
```

On Windows use `target/release/opensky-core.exe`; on Linux/macOS/WSL `bash tools/gate.sh` wraps the checks. The root GitHub workflow runs the Python check and Rust gate commands on Linux, Windows and macOS when pushed; it has not been executed here. The Rust binary is a JSONL contract runner, not a desktop GUI.

## Official Rust Anything workflow

The supplied Rust Anything repository requires its own CLI. Install/build that exact version from its extracted checkout (requires the Rust version declared in its Cargo.toml), then run `bash tools/official-unit.sh /path/to/disposable/opensky-main gateway` from `rust/app`. The script invokes the official stages for the 18 prepared synchronous adapters. The new realtime model is a **custom** stateful harness, not an official Rust Anything bridge. Neither the official gate, obligations check nor app lift has passed here. Follow `rust/MAP.md` and the original verifier's `whole-app.md` before switching callers. Do not count original recordings as Rust pass results.

## Unfinished scope

Actual WebSocket/HTTP transport, full async lifecycle including arbitrary overlapping continuations, native GUI, OS input and capture, audio devices, OCR engine, real credential store, complete Gemini/Codex/MiniCPM sessions, updater installation and packaging remain open. See `rust/SOURCE_INVENTORY.md`. No new production runtime has been enabled. Historical V3 details are in `README-v3.md`.
