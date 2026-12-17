# Migration decisions

These are working assumptions made for this checkpoint, not user-approved ADRs. No known-difference waiver has been approved.

## ADR-001: End state
Status: proposed. A standalone Rust desktop app with no Node/Electron at runtime. Node remains only the test oracle while migrating. Keep original behavior, not a redesigned simplified app.

## ADR-002: Comparison boundary
Status: proposed. Structured JSON equivalence for pure contracts; array order and error strings matter, object key order and JS number representation do not. Actual transport byte encoding, window/input side effects, cancellation and timing require additional tests.

## ADR-003: Native implementation
Status: open. Preserve Windows, macOS and Linux. Select native desktop/UI, capture, audio, OCR, secure storage and update crates only after testing API fit and original behavior. The previous eframe/Enigo prototype is archived, not an approved architecture.

## ADR-004: Safety and cutover
Status: proposed. No live input action until original focus/pointer/typing guards and confirmation flow are wired and verified; no credential storage downgrade or local-to-cloud fallback. The original remains the active app. Never mark a unit complete without gate evidence.

## ADR-005: Verification tooling
Status: proposed. Use the supplied Rust Anything CLI for per-unit bridges where supported; supplementary JSONL replay and native desktop side-effect recording are necessary for the GUI. The bundled adapter is temporary, not a permanent runtime dependency.

## Checkpoint 3 decisions

- Keep real I/O outside the contract runner. New service, vision and chat modules describe request/reply behavior and scripted effects only; no native actions or screen capture are performed.
- Keep configuration secret handling behind a storage trait; deterministic `mock:` ciphertext is a test-only representation and must never be used in production.
- English/Korean dictionary values are extracted from the original. DOM walking remains an open host responsibility.
- Common ASCII model-ID collation is a limited approximation of Node ICU; non-ASCII parity is not established.
- No waiver or accepted difference is declared. All new and previous code remains ungated; generated GitHub CI has not run here.

## Checkpoint 4 decisions (proposed, not user-approved)

- Prioritize the OpenAI Live state machine as a single migration unit, before native I/O. Deterministic virtual time and manually resolved frame/action callbacks make races reproducible. Compare ordered effects and state after each input, not only final replies.
- The Python model is an independent executable reference, not the Rust application. It covers the recorded event domain; no claim of general JS equivalence. The Rust port reuses the existing Rust command validator.
- Preserve the observed stale typed-frame rejection behavior in the compatibility model; record it as a proposed bug fix for later review, not a silently changed behavior.
- Remove inherited nested CI that referenced an absent desktop feature; the root workflow runs the Python model check and Rust parity on three platforms. CI has not run here.

## Checkpoint 5 decisions (proposed)

- Use a shared MiniCPM session implementation for actual transport and fixture replay; not a parallel model. Tokio, tokio-tungstenite and reqwest are provisional transport dependencies, under an opt-in Cargo feature. All-features tests are mandatory for verification.
- Keep local service endpoints loopback-only with no proxy, redirects or credentials. Capture and authorization belong to the desktop host; captions never enter action execution.
- Do not substitute a different OCR engine merely to mark the worker complete. Port mask separately and retain the recognition and timeout obligations.
- Record unresolved timing, error and input-domain differences in V5-REPORT; no waiver is approved. The original app remains the runtime until gates pass.

## OpenDive hardening iteration
- User-facing name OpenDive; original protocol strings and replay crate name retained for parity. Original fixtures unchanged.
- The stale-frame race and bounded resource policies are intentional proposed differences; baseline historical fixtures are not rewritten. Hardened replay is not a live provider.
- Replay tooling is opt-in (`replay-tools`); native local CLI uses production library functions, not mock credential storage. No desktop input automation, screen capture or automatic updates enabled in this checkpoint.
- Bound local HTTP to 4 MiB JSON/WAV, outbound MiniCPM to 1 MiB serialized bytes including in-flight writes. Overload fails closed, rather than retaining accepted media indefinitely; host must handle channel termination. Limits provisional pending original-provider and stress tests.
- Keep a single process and simple module boundaries; no distributed services. Typed local settings deliberately exclude secrets; no real OS vault yet. Update digest validation does not authenticate publisher.
