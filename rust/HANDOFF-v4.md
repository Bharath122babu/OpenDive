# Checkpoint 4 handoff

The original archives are unchanged. OpenAI Live was selected as the next single unit. See `app/simulation/REPORT.md` for method, results, scope and a discovered race. The previous handoff is retained as `HANDOFF-v3.md`.

- 4,430 queries replayed against the exact original app sources after hash verification, including 224 new stateful sessions with 2,935 snapshots.
- The independently executed Python model matched all 224 sessions. Five planted model faults were detected. These are not Rust test results.
- Original core tests: 8/8 passed in this iteration using the test-only socket preload.
- Rust/Cargo and official Rust Anything CLI remain unavailable. `cargo check`, Rust differential tests, official gate, obligation check and app lift are not established.
- Next: compile V4 and run the complete differential gate; diagnose mismatches rather than editing expected fixtures. Then extend the state machine to independently pending continuations and real async transport; native host, other provider sessions, secure storage, UI, OCR, updates and packaging remain open.
