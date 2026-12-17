# V4 simulation and validation report

## Method

1. Read the supplied Rust Anything skill, whole-app migration procedure and JavaScript language mapping. The official executable was unavailable; use a supplemental record/replay harness without claiming an official pass.
2. Select `app/realtime.js` as the next stateful migration unit. Hash and retain the source, generate cases before porting, and record the actual JavaScript class with a fake socket and scripted callbacks.
3. Freeze virtual time and expose explicit completion events for pending frame captures and actions. Capture effects in order, and state after each step: generation, closed, pending, queue length, rounds, speaking generation, response ID and early-started call ID.
4. Implement an independent executable Python state machine and a Rust state/effect model. Compare the Python model against the original recordings. Add the same fixtures to `cargo test` and the release binary replay, which require a real compiler.
5. Verify original source hashes and replay all prior and new cases. Plant five errors in the Python model to check that the harness distinguishes changed behavior.

## Results from actual execution

| Check | Observed |
|---|---:|
| New scenarios | 224 (44 targeted, 180 seeded) |
| Snapshot comparisons | 2,935 |
| Model matches | 224/224 |
| Model mismatches | 0 |
| Original replay | 4,430/4,430 queries, including 4,206 prior cases |
| Original `test/core.test.js` | 8/8 passed using a test-only socket preload |
| Rust gate | Not run; `cargo`/`rustc` missing |
| Official gate | Not run; `rust-anything` missing |

### Mutation test results (Python model only)

| Planted defect | Scenarios that detected it |
|---|---:|
| Accept stale frame after interruption | 1 |
| Send stale action completion after interruption | 2 |
| Execute already-started action twice | 66 |
| Treat a 500 ms old preview as fresh | 2 |
| Permit one extra action round | 1 |

Detection means the trace mismatched or the changed schedule caused an unexpected completion. It is not evidence of Rust mutation coverage. Seed: 20261215. All frames and action results are synthetic.

## New finding: source race

`stale typed frame rejection closes newer turn` demonstrates that a rejected frame capture from an old typed request closes the replacement turn. In the original `respond`, a successful frame is checked against the generation after `await`, but a rejected capture bypasses that check and the caller's catch calls `fail`. The source and simulation both reproduce the close/error effect. This is an observed compatibility issue, not a fix: a future change should guard stale capture failures by generation and receive a separate regression test and approval.

## Mapping

| Original method | Rust equivalent |
|---|---|
| constructor/open | `Model::new`, `open` |
| send/audio | `send`, `step` |
| fail/close/interrupt/stopPreview | `fail`, `close`, `interrupt`, `stop_preview` |
| ask/respond/requestResponse/sendImage | `step`, `capture`, `frame`, `request`, `image` |
| prefetch | `capture(true, ...)`, `frame`, `advance` branch |
| perform | `start_action`, `action` |
| receive | `message`, `continue_calls` |

## Limits

The simulation is not the live app. One response-done continuation is tracked at a time; arbitrary overlapping continuations, malformed protocol events, full JS error wording, untested validator domains and real transport timings are not proved. The model is deliberately limited to the synthetic scenario domain and does not open apps or perform input. The Rust model is uncompiled; all Rust mappings remain drafts. No benchmarks or performance claims, no official gate, no desktop end-to-end pass. Native cancellation, permissions, confirmation, input guards and secret storage must be tested before any production cutover. The virtual-clock model is supplementary to, not a replacement for, Rust Anything obligations and gates.

## Reproduce

From `rust/app`:

- `python simulation/check.py` — independent model and mutation check.
- `python simulation/run.py --name 'serial two tools' --summary` — readable trace.
- `node tools/verify-original.cjs /path/to/opensky-main` — all original-side stored-case replay.
- `cargo test --all-targets` and the release binary replay — actual Rust verification when toolchain is present.

Logs: `evidence/simulation-run.log`, `evidence/simulation-report.json`, `evidence/original-v4-replay.log`, `evidence/example-simulation.log`, `evidence/original-realtime-tests-v4.tap`, `evidence/local-gate-v4.log`, `evidence/official-gate-v4.log`.
