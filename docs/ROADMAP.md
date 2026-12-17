# Development roadmap

OpenDive's independent product direction is a model-flexible, local-first desktop assistant with low unnecessary inference overhead and explicit user control. The following work is proposed, not implemented or scheduled in this release.

| Priority | Workstream | Acceptance condition |
|---|---|---|
| P0 | Reproducible Rust core | Locked dependencies, successful compilation, tests and recorded contract parity |
| P0 | Platform validation | Real app launch, capture, focus, scaling, input and stop behavior verified on each claimed OS |
| P0 | Provider validation | Authorized live tests with documented model capabilities, response errors and actual usage |
| P1 | Native runtime integration | Preserve approval, cancellation and budget invariants in compiled modules |
| P1 | Richer local perception | Accessibility-based and incremental visual context with measured grounding accuracy |
| P1 | Streaming interaction | Capability-aware optional audiovisual adapters with bounded buffers and cancellation |
| P1 | Broader guided workflows | Extend the verified Notepad and Blender jobs to additional apps and multi-step requests |
| P2 | Product experience | Native overlay, configurable app discovery, OS keychain and signed packaging |
| P2 | Evaluation | Representative tasks, success rate, p50/p95 latency, actual cost and resource use |

Performance and cost changes should be accepted only when measurements show a benefit without unacceptable degradation in accuracy, usability or user control. The active runtime and the Rust research track remain separate until integration has been verified.
