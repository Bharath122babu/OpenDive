# Checkpoint 5 handoff

The original source archives are unchanged. This checkpoint adds real Rust MiniCPM WebSocket and local-service HTTP transport plus OCR preprocessing. All Rust code remains uncompiled. Read `app/evidence/V5-REPORT.md` for executed versus pending checks and unapproved differences. Earlier handoff: `HANDOFF-v4.md`.

Do not increase simulation counts in place of compilation. The next gate is `cargo test --all-targets --all-features`, including the actual loopback server tests, followed by Rust Anything verification and review. Only then wire callers. Native desktop and remaining providers remain unported.
