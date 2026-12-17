# OpenDive system design

## Current runtime architecture

The desktop runtime separates input, routing, provider communication, action validation and native effects. It uses one active request and one approved action or workflow at a time. The Rust core is a separate development track.

```text
                      Tk desktop panel
                  text / reviewed transcript
                              |
                     request coordinator
                              |
                       local intent router
                   /          |           \
          exact command    local OCR     model adapter
                |             |          bounded HTTP
                |             |               |
                |             |        strict JSON validation
                 \            |              /
                     immutable proposal
                              |
                         user approval
                              |
                       generation / expiry
                              |
               native action or supported local workflow
                              |
                    status or verified file output
```

A supported application launch or exact workflow command bypasses capture and the model. Visual local actions capture only on the device. An AI visual request stages an encoded image for review before transmission. A text-only workflow interpretation proposes reviewed parameters for a supported local job. Optional voice paths include local transcription and Gemini Live turns. [Workflow guide](WORKFLOWS.md) · [Voice setup](PROVIDERS.md#gemini-live)

## Module ownership

| Module in `desktop/opendive/` | Responsibility |
|---|---|
| `__main__.py` | CLI configuration and application startup |
| `ui.py` | Tk panel, consent, preview, worker dispatch and stale UI-result rejection |
| `core.py` | Immutable frames/actions/proposals, deterministic parsing, strict response validation and lifecycle |
| `launcher.py` | Fixed OS-specific application lookup and process launch without a shell |
| `native.py` | Primary-display capture, foreground identity, pointer/keyboard actions and fail-safe |
| `providers.py` | Four nonstreaming API dialects, configuration, transport limits and usage accounting |
| `workflows.py` | Supported job specifications, model interpretation and input review |
| `notepad_job.py`, `blender_job.py` | Cancellable execution, file verification and publication |
| `ocr.py` | Local Tesseract lookup and confident unique-label validation |
| `voice.py` | Bounded recording and local Whisper request |

## State and concurrency

Tk owns the user interface. A background worker handles capture, OCR or network I/O; a bounded queue returns results. The engine uses a generation counter, pending proposal, busy/executing flags and a lock. Stop advances the generation and discards pending work. Approval consumes a proposal once before effect execution. Locks are not held through native capture or execution; cancellation and expiry are checked before dispatch. Typing checks cancellation between chunks. The visual workflow verifies the foreground window and full-resolution pixel digest, then executes a single effect. A small race between the last validation and the OS effect remains possible.

## Cost and latency

The exact local route avoids provider charges. OCR uses a local process rather than a vision request for a known-label lookup. Remote requests use a pooled HTTP connection, bounded input/output and response bodies, no automatic retries and no accumulated conversation history. Adaptive image encoding selects the smaller of JPEG and PNG; fast mode skips the PNG pass. Approval rechecks a digest without re-encoding. This is snapshot-based assistance, not continuous audiovisual streaming.

## Trust boundaries

The user authorizes requests and effects separately. Provider configuration contains nonsecret fields and credentials come from environment variables. Network requests require HTTPS except on loopback, disable redirects and ignore ambient proxy and authentication configuration. Screen content is treated as untrusted model input. Schema validation, limited action types, visible previews and explicit approval bound native dispatch. Windows attempts to register Ctrl+Alt+Esc for global Stop. See [verification](VERIFICATION.md) for the validated scope.

## Development direction

Future work can preserve this action boundary while introducing native Rust components, richer local perception, platform adapters and optional streaming providers. The [language strategy](LANGUAGE-STRATEGY.md) explains the current implementation choice; the [roadmap](ROADMAP.md) separates proposed capabilities from shipped ones.
