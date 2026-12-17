> Archived engineering record. This document describes a prior development checkpoint, not the current product documentation. Commands and repository paths in the historical text refer to the original checkout.

> Historical baseline: see COMPARATIVE-AUDIT.md for this revision and retest evidence.

# OpenDive system design

## Architecture

```text
Tk control panel ── explicit screen/API/voice consent ── request coordinator
       │                                                      │
       │                     exact local commands / OCR ◄───────┤
       │                                                      ├── provider adapter
       │                                                      │   HTTP + bounded budget
       │                                                      │   OpenAI / Anthropic / Gemini
       │                                                      ▼
       └──── preview + one explicit approval ◄──── strict JSON action validator
                                      │
                         current generation + TTL + identity + pixel digest
                                      │
                           native input bridge (one effect)
                                      │
                             new observation by user request
```

`core.py` contains typed immutable Frame/Action/Proposal, local parser, validator and session state. `native.py` owns OS interaction. `providers.py` translates three protocol dialects, controls response size and counts known usage. `ocr.py` invokes a fixed local Tesseract executable with bounded time and validates unique confident label matches. `voice.py` validates WAV and uses literal loopback only. `ui.py` owns consent, explicit preview, worker dispatch, stale-result suppression and display. `__main__.py` validates the nonsecret configuration. The pre-existing Rust migration remains a separate component, not yet called by the bridge.

## Performance model

The fast path is exact local parsing plus local capture/approval, avoiding remote inference altogether. The remote path uses only one bounded request and no conversation history. API connections are reused when the server supports persistent HTTP. Resize and choose actual smallest image encoding before sending. The tradeoff is extra PNG encoding CPU work; a digest-only verification avoids repeating that work. Conservative screen freshness intentionally rejects changing video, blinking cursors or clocks. The 1.5 s capture/approval switch delays are a usability tradeoff, not a latency optimization. Model latency and human approval dominate complex tasks; no inference speed or Skydive-relative throughput measurement was performed.

## Security and privacy boundaries

Only a user-configured endpoint receives explicitly authorized text or images. Credentials come from an environment variable, not settings/logs. HTTPS except loopback, no redirects, no ambient proxy/auth configuration, capped response bodies, no implicit fallback. The model has no shell, no arbitrary process launcher, no direct input permissions; it returns one validated proposal. Unknown or extra fields are rejected. Every action requires approval and expires after 30 seconds. Frame digest and foreground checks reject stale actions; there remains a small time-of-check/time-of-use race with external window changes. Screen prompt injection is not solved by prompting alone. The visible review and execution restrictions are defenses, not a formal security proof. Do not use on sensitive screens or unattended. OS permission enforcement is delegated to the OS and failures reject operations; onboarding/permission detection is incomplete. Stop rejects pending generations, not completed effects. A native effect already in progress may finish; HTTP calls already transmitted may still be billed. No signed installer, sandbox or encrypted system keychain integration is supplied.

## Future gates

1. Compile and lock original Rust migration; run all fixture replays and actual official per-unit gate. Replace Python bridge layers with compiled Rust one by one, keeping behavioral tests.
2. Verify native capture/input, scaling, focus and permissions on each supported operating system. Add secure credential storage, packaging, and signed updates.
3. Validate live provider calls on separately authorized accounts, with exact model capabilities and documented pricing; add explicitly supported streaming adapters and priority cancellation.
4. Benchmark native end-to-end tasks using a fixed task set, same model and hardware, report success rate, p50/p95 latency and actual billed cost. No equivalence claim until these gates pass.
