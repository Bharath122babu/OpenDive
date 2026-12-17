# OpenDive

OpenDive is a floating desktop assistant. Tap **Talk**, say “open calculator” and review the action. Windows handles dictation and spoken replies locally. Choose **Type** for the keyboard or connect a model for general questions.

The desktop app runs in Python and starts with local commands. You can enable a compatible local or hosted model when needed. The repository also includes a separate Rust core.

## Voice and guidance

Open **Type → Options** to configure voice, opt into short-term conversation memory or run a reviewed pointer and scrolling sequence. Use **Highlight** to mark a target before acting. [Local models and Windows controls](docs/LOCAL-VOICE.md)

## What OpenDive does

- **Local interaction** includes launching a supported app, pointing, clicking, scrolling, pressing keys and typing short text. Windows supports Unicode typing.
- **Visual assistance:** capture the visible foreground window on Windows or the primary display on other platforms. Find or click an exact label using Windows UI Automation or optional Tesseract OCR, with a preview and an approval before input.
- **Bring your own model:** configure OpenAI Chat Completions, OpenAI Responses, Anthropic Messages or Gemini generateContent; compatible OpenRouter, Ollama, LM Studio and custom endpoints can use the included templates.
- **Explicit sharing:** local screenshots stay local unless you review and authorize sending them to a configured endpoint. Text-only requests can run without sending screen pixels.
- **Controlled execution** requires approval for each visual action or supported workflow. Visual actions require a fresh screenshot and matching foreground window. Stop discards pending results, including via Ctrl+Alt+Esc on Windows when the shortcut is available.
- **Cost-aware requests:** local routing, bounded payloads, configurable image encoding, reused HTTP connections, token/request counters and optional cost estimates.
- **Blender projects:** create Tidelock, an animated orrery with adjustable orbital rings, planet palette, tilt, and seed. OpenDive saves an editable project and renders two views locally. [Blender workflow and benchmark](docs/BLENDER-BENCHMARK.md)
- **Verified file workflows** save and read back a Unicode note through Windows Notepad, or rename a mesh in an existing Blender project and verify a GLB export from the saved scene frame. Exact requests run locally. You can opt in to text-only model interpretation for natural phrasing. [Workflow guide and benchmark](docs/WORKFLOWS.md)
- **Scene plans** are available through explicit commands. [Advanced workflows](docs/WORKFLOWS.md)
- **Talk** uses Windows speech recognition by default. A local Whisper server is optional. **Read** plays the current reply through Windows speech synthesis.
- **Gemini Live:** opt in to streamed voice with the option to include one reviewed Windows window. Ask for Blender guidance or draft a Tidelock project for local approval. [Gemini Live setup](docs/PROVIDERS.md#gemini-live)

## Quick start

Requirements: Python 3.10+, Tk, a graphical desktop, and normal screen/input permissions. Linux requires X11. The native workflow has been exercised on one Windows 11 machine and in an isolated Linux X11 desktop. See [verification](docs/VERIFICATION.md) for the tested configurations and remaining coverage.

```sh
cd desktop
python -m venv .venv
```

Activate the environment:

```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

```sh
# Linux / macOS
source .venv/bin/activate
```

Install and launch:

```sh
python -m pip install .
python -m opendive
```

Drag the waveform to move the bar. Choose **Type** to see the transcript and options. **Stop** interrupts speech and cancels pending work. [User guide](docs/USER-GUIDE.md)

To connect a model, copy a template from `desktop/config/`, set your model ID and credential environment variable, and launch:

```sh
python -m opendive --config config/my-provider.json
```

See [provider configuration](docs/PROVIDERS.md) for protocols, limits and local model setup.

## Design principles

| Principle | Implementation |
|---|---|
| Avoid unnecessary inference | Local parser and explicit local OCR bypass model calls |
| Preserve user control | Review, approval, expiration and cancellation boundaries |
| Bound network usage | Request, image-byte, serialized-body and reserved-output-token limits |
| Keep models replaceable | Configurable provider protocols, endpoints and model IDs |
| Measure before optimizing | Included benchmarks, smoke tests and protocol fixtures |

On the included synthetic benchmark, the application-command parser took 1.32 microseconds at the median; adaptive encoding produced a 91,140-byte image versus 197,232 bytes for fast JPEG. These are local component measurements, not app-launch, model or full-task latency measurements. See [performance and cost](docs/PERFORMANCE.md) for the complete context.

## Documentation

| Document | Purpose |
|---|---|
| [User guide](docs/USER-GUIDE.md) | Install, operate, troubleshoot |
| [Interface design](docs/INTERFACE.md) | YouTube references and the OpenDive floating bar |
| [Verified workflows](docs/WORKFLOWS.md) | Notepad, Blender mesh exports, and matched provider measurements |
| [Complex Blender challenges](docs/CHALLENGE-BENCHMARK.md) | Original briefs, animated assets, independent checks and model failures |
| [System design](docs/SYSTEM-DESIGN.md) | Current architecture and data flow |
| [Providers](docs/PROVIDERS.md) | Models, endpoints, credentials and budgets |
| [Performance and cost](docs/PERFORMANCE.md) | Measured results and cost controls |
| [Why Python and Rust?](docs/LANGUAGE-STRATEGY.md) | Runtime decision and native development strategy |
| [Verification and release scope](docs/VERIFICATION.md) | Evidence, tested environments and limitations |
| [Roadmap](docs/ROADMAP.md) | Proposed future development |

## Project layout

```text
OpenDive/
├── desktop/       # Runnable Python desktop application, config, tests and tools
├── rust/          # Separate Rust core, migration inventory, fixtures and tests
├── docs/          # Product documentation, measured evidence and engineering history
├── .github/       # Development test workflows
└── LICENSE        # MIT license and original attribution
```

## License and origins

OpenDive develops an independent product direction from an existing open-source codebase. The repository retains original Opensky attribution, license notices and migration history. See [LICENSE](LICENSE) and the [engineering archive](docs/history/README.md). Third-party dependencies retain their respective licenses.
