> Archived engineering record. This document describes a prior development checkpoint, not the current product documentation. Commands and repository paths in the historical text refer to the original checkout.

# OpenDive comparative audit — 2026-12-15

Scope: independent implementation based on public product behavior and published project documentation; not a reverse engineering of proprietary code, model weights or private protocols. Prior `OpenDive-Integrated.zip` was the implementation baseline. No competitor source was copied in this revision, and no competitor was executed locally. The Rust migration is retained unchanged. Earlier logs are historical; `evidence/retest-*` records this revision.

## Public research

| Reference | Documented capability | Lesson |
|---|---|---|
| [Skydive announcement](https://openai.com/index/meet-skydive/) and [Help Center](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac) | Continuous screen and audio input; overlapping observation and interaction; on-desktop annotations, user takeover; reported 17x/26x reaction improvement and about 2 vs 11 minutes per OSWorld 2.1 task versus earlier computer use | Model/runtime co-design is the central gap; these ratios are not comparisons with OpenDive |
| [Opensky](https://github.com/saadkamal/opensky), MIT | Cross-platform Electron app, live voice/screen providers, local models, documented smoke and latency tests | Provider coverage and packaging; compare same task across adapters |
| [Freefall](https://github.com/walidboulanouar/freefall), MIT | macOS app; separate fast decision and planning paths, preview live mode and per-stage timing | Keep model-dependent latency distinct from capture, dispatch and app response |
| [localdive](https://github.com/EschatiaLabs/localdive), Apache-2.0 | Local speech, pointing, decision and speech output models | Optional local inference can reduce provider charges; hardware latency must be measured |
| [openHiatus](https://github.com/openhiatus/openhiatus), early Windows alpha | Windows desktop assistance, guidance, model choice, push-to-talk and global stop; critical action approval planned | Native Windows experience and global stop matter; do not import its current safety limitations |
| [OpenDex](https://github.com/wassgha/opendex) | Documented interchangeable voice stack and OS keychain | Separate voice I/O from inference; keep secrets out of config |

These are README/product claims, not independently measured competitor results. Skydive's proprietary transport, models, actual internal scheduling, app-launch mechanism, frame rate, cache and costs remain unknown.

## Findings and changes in this release

| ID | Finding in input ZIP | Resolution and evidence |
|---|---|---|
| R01 | No app launcher in running bridge | Added exact local calculator/text editor commands; explicit approval; fixed OS paths/bundle IDs; no shell, model-directed launch, arguments or arbitrary executable discovery. Mocked launch + Tk tests; actual app start not verified. |
| R02 | Unnecessary captures and two 1.5 s waits for simple actions | App launch bypasses screen capture, focus wait and provider entirely. Other visual actions intentionally retain focus-settle delay and review. |
| R03 | Screen approved before seeing actual pixels | Stage captured image locally, display scaled preview and require distinct Send reviewed screen button plus confirmation. Tk test with mocked capture/provider proves no call until send. |
| R04 | Stop unavailable while hidden during model request | UI restored after capture, before API request. Stop invalidates result. No guarantee of aborting already sent HTTP calls. |
| R05 | Lock held through screen verification and native execution | Reserve once under state lock, release during capture, recheck generation and expiry before dispatch; prevent overlapping approval/plan. Cancellation and expiry regression tests. Residual check-to-dispatch race cannot be eliminated by this bridge. |
| R06 | Long typing call uninterruptible by local cancellation | Chunk typing and check cancellation between chunks; native pointer fail-safe retained. No global stop or guaranteed instant OS interruption. |
| R07 | Recording always runs full five seconds after Stop | Bounded 100 ms reads with cooperative cancellation; never send after observed cancellation. Device blocking and hardware path unverified. |
| R08 | Raw image-byte budget ignores base64 and JSON | Serialize compact request once, count exact JSON body bytes, reject exceeding session cap before transmission. Does not count headers/TLS. Loopback tests. |
| R09 | Output cap only per request | Reserve requested maximum output tokens per attempt against session cap; conservative even after failure. Not a billing guarantee. |
| R10 | No explicit text-only capability | `vision=false` rejects images before call; UI explains. Loopback tests. |
| R11 | Missing Responses dialect | Added bounded nonstreaming Responses adapter, store=false request field, strict completed text extraction; loopback tested, vendor unverified. Existing three retained. |
| R12 | Always encode twice | Optional `--image-profile fast` skips PNG; adaptive remains default for byte minimization. Benchmark measures tradeoff. |
| R13 | Prior test reports alone do not establish current functionality | Reran all 36 unit/loopback tests, X11 native and Tk smoke, real OCR, legacy Python simulator. No Rust or competitor execution. |

## Feature and performance gap register

| Feature | Skydive publicly documented | This OpenDive release |
|---|---|---|
| App opening | Broad app navigation, exact launch mechanism unknown | Two fixed local app categories; no OS-wide catalog, no model-directed launch; actual OS launch untested |
| Video and time awareness | Continuous screen observation | Explicit single snapshots only |
| Voice | Native streaming model audio and early action | Local five-second recording and reviewed transcript; no duplex voice, no TTS |
| Multi-step tasks | Integrated real-time task completion | Single action or response; manual fresh instruction required |
| Guidance | Live desktop overlay | Scaled screenshot preview and pointer movement; no transparent overlay |
| Stop and priority | User input priority and real-time monitoring | Generation invalidation, local UI stop, pointer corner fail-safe; not global, not equivalent |
| Safety | Model/runtime safety stack and consequence checks | Explicit per-action review and strict schema, no shell; no comprehensive semantic safety evaluator |
| Model and provider | Integrated proprietary stack | Four request/response dialects; no live adapters, local server compatibility depends on model; cannot support arbitrary protocol automatically |
| Capture/grounding | Native macOS product | X11 native smoke; Win/Mac untested; no Wayland, Retina scaling, multi-monitor, accessibility tree |
| Credentials | Product-managed | Environment keys; no OS keychain; cloud retention depends on provider |
| Builds | Released product | Python source bridge; Rust parity/build still open; no signed installers |
| Benchmarks | Published same-model comparison | Local microbenchmarks + regression smoke; no comparable OSWorld task success or real provider latency |

## Architecture boundary

Current: Tk controller -> exact local router / local OCR / explicit provider adapter -> immutable proposal -> user review -> foreground and pixel-digest revalidation -> one native action. Explicit local app launch is a separate fixed allowlist path. One operation in flight. Screen is never transmitted in the local route. Cloud vision goes through staged review; no automatic paid fallback, no automatic execution sequence. Counters are process-session local and reset on restart.

Future architecture goals (not implemented): capability-aware observation, optional accessibility-first grounding, event-driven capture limited to explicitly selected scopes, separate model/decision timing, verified cancellation and platform-native permission support. Evaluate them with consent and controlled desktop fixtures before enabling any additional live interaction. Never infer private Skydive internals or claim parity from a simulator. A safe evaluation should compare matched tasks, model/provider, hardware, screen resolution and approval policy, report task success and elapsed p50/p95, capture/encode/network/inference/dispatch/app-response timings, provider-reported token counts and actual billed cost, interruption behavior and false action rate. Failed and blocked tasks must be counted, not excluded.

## Measured evidence

See `evidence/retest-benchmark.json`: synthetic 1920x1080 UI, 40 samples each. Adaptive ~64 ms p50 and 91,140 bytes; fast JPEG ~47 ms p50 and 197,232 bytes. Fast saves ~26% CPU wall time on this input at >2x bytes. Adaptive saves ~54% encoded bytes vs JPEG; neither implies proportional API token cost. Exact app command recognition ~0.00132 ms (1.32 microseconds); not app startup or full task latency. Previous two 1.5s timers are bypassed for this route by code design, not timed as an end-to-end benchmark.

No real cloud requests or paid calls; local HTTP mocks only. No macOS/Windows runtime, actual calculator/editor start, microphone hardware, real provider compatibility, complete source parity or competitive latency verified. Cargo/rustc absent. Original migration inventory (18 partial, 6 draft, 13 open, 1 retained data, 0 verified) is unchanged. This is an incremental source release, not full Skydive parity or a production-ready claim.
