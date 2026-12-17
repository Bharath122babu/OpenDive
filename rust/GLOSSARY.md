# Glossary

- **LocalCommands**: deterministic command parsing and short-lived context for a completed scroll; Rust `commands::LocalCommands`.
- **Pointer mode**: original sensitive/standard/controller tolerance; Rust `guard::Mode`.
- **Label matching**: exact, unambiguous OCR text selection, not input execution; Rust `pointing::match_label`.
- **Speech**: PCM block segmentation and end-of-speech lifecycle; Rust `speech::Speech` emits ordered events; recognizer host is not ported.
- **Visibility**: parking/unparking an unfocused floating window; Rust `visibility::Visibility` describes host effects.
- **Wire codec**: request/response message shape without a transport connection; Rust `gemini_wire::Wire`.
- **Gate**: actual Rust Anything gate for a bridged unit, distinct from custom `tools/gate.sh`.
- **Lift**: final standalone application with all obligations closed and no original fallback; not reached.
