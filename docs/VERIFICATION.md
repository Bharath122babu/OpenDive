# Verification and release scope

## Windows evidence

The Windows floating bar has a speech test in `desktop/tests/speech_ui_smoke.py`. It synthesizes a phrase into memory, recognizes it with Windows speech, then supplies the transcript to the UI and checks approval, spoken response dispatch and Stop. This does not test room audio. Gemini Live UI tests use a simulated provider.

## Original Linux and archive evidence

The following measurements belong to the original source release and its isolated Linux test environment.

| Verification | Recorded result | Evidence |
|---|---|---|
| Unit and HTTP loopback tests | 36 passed | [test log](evidence/retest.log) |
| Native X11 smoke | Capture, foreground identity, approved click, duplicate and changed-screen rejection, startup and stop | [native log](evidence/retest-native.log) |
| Tk workflow | Real UI; mocked launcher/provider, reviewed-screen send/discard | [UI log](evidence/retest-ui.log) |
| Tesseract | Actual local unique-label match and no-match rejection | [OCR log](evidence/retest-ocr.log) |
| Legacy Python simulation | 224/224 scenarios; 2,935 snapshots; five mutation categories detected | [simulation log](evidence/retest-simulation.log) |
| Local synthetic benchmark | Component timing and encoded sizes | [benchmark](evidence/retest-benchmark.json) |

The isolated X11 tests verify that environment. The legacy simulator results belong to the Python simulation. The Windows and provider reports above cover the newer platform and live model tests.

## Run verification

From `desktop/` in the installed environment:

```sh
python -m unittest discover -s tests -v
# Linux, disposable Xvfb desktop only:
bash tools/test-native.sh
# Optional local Tesseract + DejaVu test font:
python tests/ocr_smoke.py
python tools/benchmark.py
```

The Linux smoke script uses an isolated display. The Windows smoke test moves the pointer and sends keystrokes to its own fixture, so run it in a Windows session available for testing. For a source checkout, set `PYTHONPATH=.` first. [CI definitions](../.github/workflows/)

## Original archive release boundaries

- Supported local commands and the single-action workflow are implemented. App launch resolution and the UI path have mocked evidence; actual application launch is unverified.
- Windows/macOS paths, microphone hardware, real Whisper server and actual cloud provider requests require platform or service validation.
- Continuous audio/video streaming, multi-step autonomous tasks, accessibility-tree integration, transparent live overlay, global stop, system keychain, signed installers and automatic model routing are not implemented in the active desktop runtime.
- The retained Rust crate is not linked into the Python app and has not passed its compiler/parity gates in the supplied evidence.

Engineering history is retained in the [archive](history/README.md), including the earlier detailed audit and outstanding migration findings. These limitations do not negate the implemented workflow; they define its tested boundary.
