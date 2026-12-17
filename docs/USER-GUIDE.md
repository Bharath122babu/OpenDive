# User guide

## Install

Follow the [quick start](../README.md). Use a regular desktop account. Install your distribution's Tk package if Tk is missing on Linux. Optional Tesseract OCR must be installed separately and available to the application. On macOS, Screen Recording and Accessibility permissions may be required. The Windows smoke test covers a single primary display. Multi-display, mixed scaling, Wayland and macOS remain outside the validated scope.

## Floating bar

Drag the waveform to move OpenDive. Tap **Talk** and speak once. Windows listens for a phrase using the default microphone and an installed speech recognizer. Try “open calculator”. The bar expands with the transcript and a proposed action. Check it before approving. Use **Stop** to discard a mistake or interrupt speech.

**Type** opens the editor. Press Enter or choose **Prepare**. **Read** speaks the current reply on Windows. Under **Options**, turn off **Speak replies after Talk** for silent responses. **Hide** collapses the panel and **×** closes OpenDive.

Windows dictation and playback use System.Speech through Windows PowerShell. Local commands work without a key. General questions require a configured model. Talk prepares the transcript automatically, with a separate confirmation before sending text or sharing an image. By default, each tap starts one turn. [Conversation, corrections, memory, highlights and sequences](LOCAL-VOICE.md) are available under Options. Gemini Live is optional.

## Local interaction

Start without `--config` to use local commands only.

| Input | Result after preparation and approval |
|---|---|
| `open calculator` | Launch a supported installed calculator |
| `open text editor` or `open notepad` | Launch a supported installed text editor |
| `scroll down` or `scroll up 2` | Scroll the active target |
| `press tab` | Press an allowed navigation/editing key |
| `point 500 500` | Move the pointer to the center of the captured image |
| `click 500 500` | Click the center of the captured image |
| `type hello` | Type up to 500 printable characters. Windows supports Unicode. |
| `find label File` | Locate a unique visible label and propose pointing |
| `click label Search` | Locate a unique visible label and propose clicking it |

Coordinates use a normalized 0–1000 range. Application launching is restricted to the installed calculator and editor choices. Both launch paths were exercised on the Windows test machine.

Windows looks for an exact named control through UI Automation first. The local route also recognizes `click the button labeled "Search"`. A known duplicate is rejected. If Windows exposes no match, the optional Tesseract engine searches the captured pixels. Inspect the preview before approving a click, especially if labels are repeated or the window is partly covered. For OCR packages with a separate language directory, set `TESSDATA_PREFIX` to the path containing `eng.traineddata`.

For an application launch, enter the request, select Prepare, then Approve one action and confirm. No screen or provider request is needed. For visual actions, select Prepare and switch to the intended foreground window within the 1.5-second capture delay. Inspect the preview and approve. Windows proceeds once the same window has held focus briefly. On other platforms the approval delay is 1.5 seconds. Windows uses the visible client area of the foreground window on the primary display, so coordinates are relative to that area. Overlapping windows and overlays are visible in the screenshot if they cover it. Clicks and scrolls are rejected when the screen position is over another window. If the window moves or the captured pixels change, prepare again. Proposals expire after 30 seconds.

## AI assistance

Configure an endpoint and open **Options**. Enable **Use model for other requests**. For a visual request, enable **Review a screenshot before sharing**, then inspect the captured preview and confirm **Send reviewed screen**. A text-only request has its own confirmation. Executing a visual action requires a fresh screenshot and the same foreground window. [Provider configuration](PROVIDERS.md)

A compatible model returns a text response or a single action proposal. Inspect the result and approve only what you intend. Prepare a fresh request for the next visual action. To finish a supported Notepad or Blender job with one approval, use [verified workflows](WORKFLOWS.md). Keep sensitive screens and secrets local.

## Optional voice

Install optional audio dependencies in the activated environment:

```sh
python -m pip install '.[audio]'
python -m opendive --whisper http://127.0.0.1:8080/inference
```

A compatible local Whisper server must accept whisper.cpp-style multipart WAV requests and return JSON containing `text`. Start the server first and confirm that your microphone is available to PortAudio. With --whisper, **Talk** captures five seconds and prepares the returned transcript. Audio is held in memory by OpenDive. The local server has its own data-handling behavior. Windows tests exercised the microphone and a local whisper.cpp server separately. [Windows baseline](WINDOWS-BASELINE.md)

## Troubleshooting

| Symptom | Check |
|---|---|
| No local match | Use an exact supported command or configure and explicitly enable a compatible provider |
| Desktop unavailable | Check permissions, Tk, graphical session and X11 on Linux |
| Screen changed | Prepare again with a stable target window; blinking cursors and changing content may invalidate a proposal |
| No supported installed app | Install a calculator or text editor from the launcher's supported choices |
| Provider error | Verify endpoint, model ID, credential environment variable and model capabilities; no automatic retry occurs |
| No OCR match | Verify Tesseract installation and that the label is clear and unique |
| Budget exhausted | Review the session limits and usage; adjust configuration deliberately if appropriate |

**Stop** discards pending work. Press **Esc** when OpenDive has focus. On Windows, **Ctrl+Alt+Esc** works while another window is active when OpenDive has registered the shortcut. Options shows the available keys. Already completed actions and previously sent model requests may still take effect.

[Optional offline Whisper, Silero, Kokoro and Qwen setup](LOCAL-VOICE.md)
