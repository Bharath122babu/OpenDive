# Dependency research checkpoint

Source evidence: original `package.json`, `app/main.js`, `app/native.js`, `app/linux.js`, `app/label-worker.js`, `app/providers.js`, and `app/updates.js`; verification guidance in the supplied Rust Anything skill. This is a local source review, not a current crates.io compatibility audit.

- Electron currently owns browser windows, IPC, desktop capture, system integration and lifecycle. Native Rust desktop replacement is an unresolved architectural choice; eframe is not an automatic equivalent.
- `koffi` FFI and Linux subprocess adapters implement native input and key state. A candidate Rust abstraction must expose exact pointer alignment, keyboard state, DPI conversion and cancellation. Do not substitute a generic input crate without proving these contracts.
- `ws` handles realtime providers. A Rust WebSocket stack must preserve each provider's event ordering, bounded queues and cancellation.
- Tesseract WASM and trained data are used for OCR. A Rust OCR binding or local worker needs same confidence/geometry semantics, timeout and image limits.
- Electron safeStorage and electron-updater provide OS-specific security behavior. Replacements require tested keychain behavior, no basic-text fallback and release/manifest/asset verification.
- Current core dependencies are serde, serde_json, regex, unicode-normalization, url and base64. Their build and semantic fit are not verified in this environment. No lockfile or dependency performance evidence exists.
