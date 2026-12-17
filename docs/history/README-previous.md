> Archived engineering record. This document describes a prior development checkpoint, not the current product documentation. Commands and repository paths in the historical text refer to the original checkout.

# OpenDive — comparative audit release

**Current revision:** see [comparative audit and competitor research](COMPARATIVE-AUDIT.md). Added fixed local app launching, staged screen review, cancellation fixes, Responses adapter, explicit provider vision capability, output reservation and serialized request budget, plus selectable encoding profile. Existing Rust inventory remains unchanged.

This source package preserves the uploaded OpenDive Rust migration, and adds a runnable, separately tested desktop bridge in `desktop/`. **It is not a pure Rust release, a full Opensky port, or a verified Skydive equivalent.** Cargo/Rustc and dependency download access were unavailable in the audit environment. The original source inventory remains authoritative for Rust parity. The Python bridge is a deliberate fallback so the new vertical slice can be tested rather than delivering another entirely uncompiled rewrite.

## Run the desktop application

Use Python 3.10+ with Tk, a single display at matching screenshot/input resolution, and normal OS screen capture/input permissions. Linux requires X11 (not Wayland). On macOS, grant Screen Recording and Accessibility permissions through System Settings; Retina scaling and macOS window detection have not been validated. Windows/macOS builds have not been tested here. Do not run as administrator.

```sh
cd desktop
python -m venv .venv
```

Activate the virtual environment (`.venv\Scripts\Activate.ps1` on Windows PowerShell; `source .venv/bin/activate` on Linux/macOS), then:

```sh
python -m pip install .
python -m opendive
```

Linux may need your distribution's Tk package. Tesseract OCR is optional for `find label ...`. To test a provider, copy an example from `desktop/config/`, replace `YOUR_MODEL_ID` with a model supported by your provider, and set the credential environment variable in your terminal (not in the JSON file). Then run:

```sh
python -m opendive --config config/my-provider.json
```

For an OpenAI-compatible local server choose the Ollama or LM Studio template; the local model server must already be running. For a cloud model use a configured API key and billing account. Use only endpoints you trust. For a model that supports vision, enable the screen checkbox, review the captured image, then select Send reviewed screen and explicitly confirm sharing. Text-only requests do not include screen pixels. Local actions capture locally for approval and freshness checking, without API calls.

Try `open calculator` or `open text editor` (only fixed supported installed apps, explicit approval, no screen/API). `open notepad` aliases the text editor. Actual OS app launch is not tested here. Try `scroll down`, `press tab`, `type hello`, `click 500 500`, or `find label File` (exact OCR label). Coordinates are normalized to 0–1000. When preparing, switch to the intended window; review the screenshot and one action. On approval, switch back to that same window. If the screen changes, the action is rejected. The stop button discards pending work; it cannot undo completed effects or guarantee cancelling a remote request already sent. Pointer corner fail-safe remains enabled. No unattended execution or automatic sequence execution is provided.

Optional 5-second microphone recording and local Whisper server transcription:

```sh
python -m pip install '.[audio]'
python -m opendive --whisper http://127.0.0.1:8080/inference
```

The endpoint must accept whisper.cpp-style multipart WAV requests and return JSON with `text`. The mic path requires working PortAudio and OS permissions. Recording is in memory only; review the transcript before using it. The microphone hardware path was not tested here.

## Cost and latency policy

The exact local route and explicit local OCR never invoke a model. API route: one call per request, no automatic retries/fallback, no unbounded history, configurable output limit, per-image and per-session image-byte caps, request-count cap, pooled HTTP session, no redirects. Default maximum is 12 API calls per process session, 512 requested output tokens per call, 500 KB per image, 3 MB total raw encoded image bytes (base64 overhead is extra). Images are scaled to 1280 px maximum by default; choose `--max-edge 768` for smaller inputs. The default adaptive encoder chooses the smaller of JPEG and fast PNG. `--image-profile fast` skips the PNG pass for lower encoding latency at potentially higher transfer size. Session budgets also count serialized JSON bytes (default 6 MB) and reserved output tokens (default 6144). Set `vision=false` for text-only providers. Approval rechecks a full-resolution screen digest without re-encoding.

API usage counters distinguish missing usage. Optional `input_usd_per_million` and `output_usd_per_million` fields estimate known-token charges; not a billing ceiling. Image billing, hidden reasoning tokens, caching, failed requests, and vendor pricing may differ. Use provider-side spending controls for a real money limit. API model compatibility is protocol-specific; unsupported providers need an adapter. There is no universal API contract.

## Verification

```sh
cd desktop
python -m unittest discover -s tests -v
# Linux, disposable Xvfb desktop only
bash tools/test-native.sh
# Optional Tesseract + DejaVu test font on Linux
python tests/ocr_smoke.py
python tools/benchmark.py
```

For source-checkout execution without installation, set `PYTHONPATH=.` (PowerShell `$env:PYTHONPATH='.'`) first. See `docs/evidence/` for actual logs. 36 unit/loopback tests pass, plus native X11 smoke, staged-screen Tk smoke (mocked provider and launcher), and real OCR smoke. See `docs/evidence/retest-*` for current logs. The old Python simulator passed 224/224 scenarios; this does not verify the Rust implementation. No cloud credentials were used and no cloud request was made during testing.

## Design and open issues

See `docs/SYSTEM-DESIGN.md`, `docs/AUDIT-CLOSURE.md`, `docs/ORIGINAL-CHECKPOINT.md`, `rust/SOURCE_INVENTORY.md`, and `rust/app/evidence/OPENDIVE-REPORT.md`. Existing Rust sources and original fixtures are retained unchanged. No verified full Rust migration or release binary is claimed.
