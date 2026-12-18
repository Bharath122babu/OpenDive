# OpenDive

OpenDive is a floating desktop assistant for Windows. Speak or type a goal, review the proposed action, and use **Stop** to cancel pending work.

The local Qwen launcher uses the model to interpret requests before answering, proposing an app launch or asking to inspect a window. Whisper handles speech recognition and Kokoro reads replies aloud.

**Development status** — The latest desktop session, voice interruption and recovery changes await [manual Windows validation](docs/WINDOWS-LIVE-TEST.md).

## Quick start

For the full local assistant use Python 3.13 and a Vulkan GPU. Run these commands in PowerShell from the repository root.

```powershell
cd desktop
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[local-voice]"
.\.venv\Scripts\python.exe -m opendive.models
.\.venv\Scripts\python.exe tools/launch_local.py
```

Choose **Talk** or **Chat → Send**. Try asking “What does the selected option mean?” Approve screen inspection only when the intended window is visible. Content covering that window may also appear in the capture.

For basic commands without model downloads, install the base package in a virtual environment from `desktop` with `python -m pip install .` and run `python -m opendive`.

## Guides

- [User guide and troubleshooting](docs/USER-GUIDE.md)
- [Local voice, models and privacy](docs/LOCAL-VOICE.md)
- [Manual Windows acceptance tests](docs/WINDOWS-LIVE-TEST.md)
- [Provider configuration](docs/PROVIDERS.md)
- [Performance and cost measurements](docs/PERFORMANCE.md)
- [Optional file and Blender workflows](docs/WORKFLOWS.md)

## Project layout

```text
OpenDive/
├── desktop/       # Runnable Python desktop application, config, tests and tools
├── rust/          # Separate Rust core, migration inventory, fixtures and tests
├── docs/          # Setup, workflows and Windows validation
├── .github/       # Development test workflows
└── LICENSE        # MIT license and original attribution
```

## License and origins

OpenDive develops an independent product direction from an existing open-source codebase. The repository retains original Opensky attribution, license notices and migration history. See [LICENSE](LICENSE) and the [source inventory](rust/SOURCE_INVENTORY.md). Third-party dependencies retain their respective licenses.
