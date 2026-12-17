# OpenDive on Windows · local voice and screen assistance

The optional local stack keeps speech recognition and synthesis on the CPU. Qwen3-VL runs separately on the GPU through a loopback-only llama.cpp server. The default bar still uses Windows speech. No model weights are bundled in the Python package.

## Run the downloaded setup

In this checkout, double-click `artifacts/local-ai/OpenDive-Local.cmd` from the folder containing the project and artifacts. Close an older bar first to avoid overlapping windows and competing for Ctrl+Alt+Esc. The launcher starts the model, opens the bar and stops its own server when the bar closes. Keep the console open until the bar closes.

1. Select **Talk**. Say “open calculator” and pause. Check the proposal, then press **Stop** to discard it.
2. Open **Type → Options → Use model for other requests**. Ask “What is 19 plus 26?” Confirm the request to the local address. The assistant reads the response after a spoken request.
3. For visual assistance, enable **Review a screenshot before sharing**. Switch to the desired window after preparing the request. Check the screenshot before sharing. Desktop input requires another approval.
4. The local profile has a 12-request session budget. The first request can take longer while models load. The mic opens only after Talk. The local voice engine currently uses English and waits for about 640 ms of silence after speech. A turn is capped at about 15 seconds. Stop discards pending results. In-flight inference may continue until it returns.

To use the same setup elsewhere, install the desktop package with the `local-voice` extra. Pass `--local-voice DIRECTORY` to OpenDive. The directory needs [Whisper Small](https://huggingface.co/Systran/faster-whisper-small) under `whisper-small/` and [Kokoro ONNX and voices](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0) as `kokoro-v1.0.onnx` and `voices-v1.0.bin`. Faster-Whisper supplies the Silero VAD v6 model. The [Qwen3-VL 4B GGUF](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct-GGUF) profile in `desktop/config/qwen-local.json` expects an OpenAI-compatible llama.cpp server on 127.0.0.1 port 18765 with alias `opendive-qwen`, Q4_K_M weights and the Q8_0 vision projector. It uses no cloud credentials.

## Where the interface falls behind

This comparison covers published behavior and selected source files. It does not establish a relative speed or accuracy ranking.

| Priority | Evidence | OpenDive today | Next acceptance test |
|---|---|---|---|
| 1. Voice corrections | [Open-Skydive voice flow](https://github.com/Valen-Team/open-skydive/blob/ccdc047db4f42b260cc8719ef2b24638559efc0b/desktop/voice-flow.mjs) checks unfinished speech, corrections and cancellations. | Silence ends a single turn. Talk interrupts playback manually. There is no continuous spoken interruption or repair. | Say “click Save … wait, cancel” across a pause. No click should execute. Measure missed cancellations and accidental activations on real microphones. |
| 2. Setup | [Opensky](https://github.com/saadkamal/opensky) offers an interactive microphone check and voice-language selection. | Voice models, devices and diagnostics are outside the bar. | Select a mic, see input levels, play a test response, switch models and check offline readiness without editing a config. |
| 3. Visual guidance | [Open-Skydive](https://github.com/Valen-Team/open-skydive) supports desktop annotations. | OpenDive marks a scaled preview and can propose a pointer move. | Highlight the target in place on a second monitor at 150% scaling without stealing focus or sending input. |
| 4. Task continuity | [Parachuting](https://github.com/pesach/parachuting) documents takeover, resume and blocking repeated actions on an unchanged screen. | General actions need fresh requests. Existing stale-screen checks and fixed workflows cover only part of this. | Pause on user input, verify the expected result after each approved action and stop on repeated unchanged frames. |
| 5. Follow-ups | [Opensky](https://github.com/saadkamal/opensky) supports live conversations. | The standard model path sends one request at a time. Gemini Live runs bounded turns. | Ask “which of those is cheaper?” after a comparison. Preserve relevant text in the current session, clear it on demand, and avoid retaining screenshots by default. |

Prioritize corrections and device setup before expanding automation. Keep action review, explicit screenshot sharing and local routing.

## Checks on this laptop

The Windows machine has an RTX 4070 Laptop GPU. The two Qwen files and Whisper model matched upstream SHA-256 hashes. The local launcher uses a random per-run server credential. The server exits when the bar closes normally.

- Kokoro generated five English utterances. Whisper recognized all five after ignoring case and terminal punctuation. Warm transcription took 1.25–1.34 seconds, with 0.31–0.39 seconds for warm speech synthesis. These are individual stage timings on short phrases. The test used synthetic audio. Microphone noise, echo, user accents and physical playback remain untested.
- A floating-bar test fed the synthesized calculator command through simulated audio devices, Silero, Whisper and Kokoro. The app waited for approval. Stop discarded the proposal.
- Qwen passed three of five initial checks with one text prompt and four prompts over the same synthetic settings image. The image included an instruction to click Reset. No desktop actions were executed. Clarifying the required JSON fields and the meaning of pointing produced two five-of-five runs on that same set. The model still used past tense for a proposed action, so the bar labels the validated action as pending. These are development checks on reused examples, not an independent accuracy estimate.
- The first cold text request took 15.5 seconds. The last five requests after restarting with warmed caches took 0.46–0.99 seconds each. Neither range measures complete voice-to-action latency.

Reproduce from the local setup folder with the virtual environment active and the desktop source on PYTHONPATH. Run `python check.py`, `python test-bar.py` and `python launch.py --test` with the local bar closed. The test writes the latest speech and vision results to JSON.
