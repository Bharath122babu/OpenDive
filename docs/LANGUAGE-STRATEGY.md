# Why Python and Rust?

OpenDive currently has two implementation tracks: a runnable Python desktop application and a separate Rust core. Python is the active integration runtime; Rust is the intended native-development direction. This is not a mixed-language executable and Python does not currently invoke the Rust core.

## Why the desktop application uses Python

During the integration work, Cargo and rustc were unavailable, and downloading the Rust toolchain failed in the recorded development environment. A pure-Rust desktop rewrite could not be compiled or tested there. Python made it possible to assemble and actually exercise a graphical panel, screen capture, input, OCR, provider transport and the approval workflow with available dependencies. Pillow, PyAutoGUI, Tk and requests supply those integration points. The supplied evidence therefore verifies the Python desktop path rather than an uncompiled replacement.

This is a delivery and verification decision, not a claim that Python is inherently faster or safer than Rust. Many local operations already call native libraries or wait on OS, network or model I/O. Changing language alone does not remove those delays. The measured parser time is already small relative to image processing and visual approval delays.

## What Rust contains today

The `rust/app/` crate retains command parsing, audio/speech processing, OCR preprocessing, provider and protocol logic, state machines, local service support, transport components and replay fixtures. Its source inventory records 18 partial, six draft, 13 open and one retained data migration, with zero fully verified original-file migrations. No Cargo lockfile or verified Rust release binary was supplied. The standalone Python simulator verifies its own modeled behavior, not the compiled Rust implementation.

## Proposed native-development strategy

| Stage | Engineering gate |
|---|---|
| 1. Establish a reproducible build | Generate and review Cargo.lock; compile and run Rust tests and replay gates |
| 2. Establish behavioral contracts | Keep the desktop tests as acceptance criteria for local actions, limits and stale-result handling |
| 3. Profile the running application | Measure capture, encoding, OCR, provider latency and native dispatch separately |
| 4. Port measured hot paths and state management | Replace modules only after equivalent behavior and meaningful performance or deployment benefits are demonstrated |
| 5. Integrate native platform hosts and UI | Validate permissions, coordinates, interruption and packaging on each OS |
| 6. Release a native runtime | Require reproducible builds, cross-platform tests and end-to-end benchmark results |

A temporary Python-to-Rust interface may be considered during migration, but no FFI integration is present in this release. The goal is a maintainable, native runtime with verified behavior rather than Rust source code for its own sake.
