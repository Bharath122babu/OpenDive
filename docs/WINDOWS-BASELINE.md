# Windows baseline and model evaluation

## Desktop verification

The Windows 11 test machine used build 26300, Python 3.13.17, Tk 8.6.15, a 1920 × 1080 primary display, and an RTX 4070 Laptop GPU with 8 GiB of VRAM. The Python wheel built and installed in a separate environment. Its installed command started. The desktop fixture exercised window capture, coordinate mapping, click, pointer movement, scroll, keyboard input with punctuation, focus changes, moved windows, changed pixels, duplicate approvals, and Tk prepare, approve, and stop. Direct approval through pointer dispatch took a median of 68 ms over 15 samples and one Tk approval reached the fixture in 397 ms. Ctrl+Alt+Esc cancelled a pending action with the fixture in the foreground in 105 ms. Approval timings exclude the initial 1.5-second capture delay and user review time. [Native results](evidence/windows-native-verification.json)

Windows captures the visible client area of the foreground window and pins its position through approval. Covered parts of the window can show the covering content in the preview. Rounded corners are masked. A change to the captured pixels, the window location, the display geometry, or the foreground target requires a new proposal. Windows performs a hit test before clicking or scrolling. The approved window must be under the pointer for scrolling. A focus change interrupts subsequent typing chunks. The operating system can still change state between the final check and input dispatch.

The allowlisted Calculator and Notepad commands opened their applications. On a separate native WinForms fixture, `click label` found a unique accessible name, waited for approval, clicked it, and `find label` located the resulting status text. Duplicate accessible names were rejected. Cold lookup and capture took 572–768 ms across two runs, with zero provider calls. Tesseract read a clean Windows OCR fixture. On the more challenging styled fixtures at 1280 pixels it found only 1 of 8 exact targets and declined all 16 absent or duplicated targets. UI Automation makes the local path less dependent on screenshot typography. A real local whisper.cpp server recognized the expected word in a public speech sample over loopback. The default microphone returned a valid one-second buffer of 16 kHz mono, signed 16-bit audio during a separate hardware test.

The separate Rust core compiled and passed 23 tests on Windows. Its archived `v3_sync_replay` gate failed with 100 mismatches in 824 cases, including fixtures that expected the JavaScript error `placeLabel is not defined`. The legacy Python simulator passed 224 scenarios and 2,935 snapshots after its fixture reads were switched to UTF-8. The Python desktop backend runs independently of the Rust core.

Coverage still needed for a Windows release includes additional Windows builds and hardware, mixed DPI and multi-monitor setups, elevated targets, microphone interruption, and installer signing. OpenDive also has verified local Notepad and Blender workflows. Persistent real-time interaction and general multi-app planning remain open. [Workflow measurements](WORKFLOWS.md)

## Grounding and cost

`desktop/tools/evaluate_grounding.py` generates screenshots with known target boxes. It checks literal labels, requests that describe a control's purpose, and cases where a target is absent or duplicated. A coordinate counts as correct only if it falls inside the intended target. Refusing to act is correct on an absent or duplicated target. No model output is executed. Errors count against the planned sample size. OCR is evaluated only on literal-label cases.

| Lane | Correct | Median | p95 | Input tokens | Output tokens | Standard paid estimate |
|---|---:|---:|---:|---:|---:|---:|
| Gemini 3.1 Flash-Lite, 1280px, default media resolution | 7/8 | 6.82 s | 10.03 s | 10,862 | 251 | $0.003092 |
| Gemini 3.1 Flash-Lite, 768px, low media resolution and schema | 8/8 | 3.55 s | 6.93 s | 4,174 | 288 | $0.001476 |
| Same tuned profile, second seed | 15/16 | 1.53 s | 6.66 s | 8,355 | 494 | $0.002830 |
| Qwen3-VL 2B, local Vulkan, 1,024 minimum vision tokens | 0/8 before timeout | 15.05 s | 15.07 s | unavailable | unavailable | $0 API fees |

On the paired eight fixtures, the tuned profile sent 44% fewer image bytes and used 62% fewer input tokens. Its estimate at Google's published paid rates fell 52%. The bench measures encoding through proposal and includes network and model variability. The Gemini dashboard is the source of actual charges. The second project returned HTTP 403 for generation and reported that free-tier generation is unavailable for that project. [Google pricing](https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite) · [Gemini limits](https://aistudio.google.com/docs/rate-limits) · [Sanitized measurements](evidence/windows-gemini-grounding.json)

The local Qwen run hit OpenDive's 15-second response-read limit on all eight cases. This profile is unsuitable as the default. Gemini 2.5 Flash-Lite appeared in the model list but generation returned HTTP 404. Its timing rows are provider errors and do not measure inference. OpenRouter and NVIDIA did not have credentials for this run. [Qwen model](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF) · [Local model evidence](evidence/windows-local-vision-grounding.json)

OpenRouter's Gemma 4 26B A4B free endpoint and NVIDIA's Nemotron 3.5 Super VL free endpoint are candidates for the same generated fixtures. UI-TARS 1.5 7B and Fara-7B are open-weight computer-use candidates that would need measured latency and a compatible adapter. A free hosted endpoint can have request limits and a separate data policy. An open weight license does not predict performance on this laptop. [OpenRouter Gemma](https://openrouter.ai/google/gemma-4-26b-a4b-it:free) · [NVIDIA Nemotron](https://build.nvidia.com/nvidia/nemotron-3.5-super-vl-120b-a12b/build) · [UI-TARS](https://huggingface.co/ByteDance-Seed/UI-TARS-1.5-7B) · [Fara](https://huggingface.co/microsoft/Fara-7B)

OpenAI reports about two minutes per OSWorld 2.1 task for Skydive, compared with about eleven minutes for its previous system using the same model. OpenDive's timings cover individual proposals or approved actions. A head-to-head requires the same tasks, success criteria, approval rules, and end-to-end timing on each supported platform. [OpenAI Skydive benchmark](https://openai.com/index/meet-skydive/)

OpenDive now handles deterministic commands and accessible Windows controls locally, with optional OCR and a separate bounded Gemini route. Broader automation should be judged by completed tasks, wrong actions, user interventions, p50/p95 time, and billed cost per successful task. Full-screen streaming can be reserved for workflows that need continuous observation.

## Reproduce in PowerShell

From `desktop/` in the installed environment:

```powershell
python -m unittest discover -s tests -v
$env:PYTHONPATH = '.'
python tests/windows_smoke.py --interactive
python tests/windows_accessibility_smoke.py --interactive
python tools/evaluate_grounding.py --ocr --cases 32 --max-edge 768
python tools/evaluate_grounding.py --config config/gemini-flash-lite.example.json --allow-remote --cases 8 --max-edge 768 --interval 1.2
```

The interactive smoke test sends mouse and keyboard input to its own Tk fixture. Run it without using the desktop during the test. The OCR lane needs `tesseract` and English language data. The Gemini lane needs `GEMINI_API_KEY` in the environment of the benchmark process and sends only generated fixtures.

## Layout replay repair

The baseline above describes the archived run. The JavaScript fixture generator loaded overlay.js without label.js. The repair loads both in renderer order. Only the 100 label cases containing the missing-function error were regenerated from the [original label renderer](https://github.com/saadkamal/opensky/blob/e3da243a09f201767f116b62b1c1880e1b5a03b5/app/label.js). Its SHA-256 matches the source inventory. The new Windows run passed 24 Rust tests and matched all 4,430 replay cases.
