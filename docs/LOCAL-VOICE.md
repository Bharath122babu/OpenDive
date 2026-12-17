# OpenDive on Windows · local voice and screen assistance

The optional local stack keeps speech recognition and synthesis on the CPU. Qwen3-VL runs separately on the GPU through a loopback-only llama.cpp server. The default bar still uses Windows speech. No model weights are bundled in the Python package.

## Windows x64 setup

Use Python 3.13 and a Vulkan GPU. In an activated virtual environment, run these commands from `desktop`.

```powershell
python -m pip install ".[local-voice]"
python -m opendive.models
python tools/launch_local.py
```

The installer verifies SHA-256 hashes before accepting the files. It needs about 3.8 GB plus dependencies and extraction space. The default directory is `~/.opendive/models`. Set `OPENDIVE_MODELS` to reuse an existing directory. The launcher selects Vulkan0 and starts a private loopback server for the duration of the session. Leave its console open. Close any previous bar first.

## Voice, settings and conversation

Open **Type → Options → Voice & models**. Choose a trusted provider JSON from `desktop/config`, select an offline voice folder, verify or download the files, and try **Test mic** or **Play sample**. The mic meter samples three seconds and retains only peak levels during the check. Choose **Apply** to use the selection for this session. Windows speech uses the system audio devices. The app's device selectors apply to the local Whisper and Kokoro engine. Downloading files does not start the server. Use the launcher above for Qwen.

- **Use model for other requests** turns on the selected model. For a visual question, enable **Review a screenshot before sharing** and confirm the captured image first.
- **Remember four text turns** keeps up to four short text-only exchanges in memory. Follow-up text requests to the same provider can include that context. Screenshots, action proposals and workflow results stay out of memory. **Forget**, disabling memory, switching profiles or closing OpenDive clears it.
- **Conversation** asks permission at Talk and reopens the mic after each text answer. With the launcher profile, consent allows subsequent local Qwen text requests automatically. Remote text requests and screen sharing still require separate confirmations. The profile allows 12 model requests per launch. If approval is needed, the listening loop ends.
- With Whisper and Kokoro, use headphones. Speaking while the follow-up mic is active interrupts playback. The app listens in bounded turns of up to 15 seconds. The default Windows voice path waits for playback to finish. There is no acoustic echo cancellation. Recognition language is selectable, while local commands and Kokoro output are tuned for English.
- Try “scroll down, actually scroll up” to replace an instruction. “Wait” or “cancel” discards the current spoken request. Incomplete phrases can carry into the next utterance. Press **Stop** to exit conversation, including during model processing. Stop discards pending results but cannot retract data already transmitted or actions already sent.

## Guidance and sequences

Try `find label Help`, switch to the target window and select **Highlight**. Return to that window. OpenDive verifies it and places a click-through ring on the primary Windows display for 2.5 seconds. This does not move the pointer. Mixed-DPI and secondary displays remain unverified.

Use `point 250 500 then point 750 500` or `scroll down then find label Help`. The bar handles up to six navigation steps. With a model enabled, `plan scroll down then find the label Support` requests an editable draft. Review and prepare the result. Each model draft is text-only. Arbitrary code, typing and unsupported actions are rejected by the draft parser.

By default, approve each step and use **Next step** to prepare the remainder. **Run reviewed scroll / point sequence** permits one confirmation for an explicit sequence containing only normalized pointer moves and scrolling. Manual input between steps, changed focus, unexpected geometry or an unchanged scroll result pauses progress. Check the result before continuing. Pixel changes alone cannot prove semantic success. Clicks and key presses still require separate approval.

## Checks on this laptop

The Windows machine has an RTX 4070 Laptop GPU. The two Qwen files and Whisper model matched upstream SHA-256 hashes. The local launcher uses a random per-run server credential. The server exits when the bar closes normally.

- Kokoro generated five English utterances. Whisper recognized all five after ignoring case and terminal punctuation. Warm transcription took 1.25–1.34 seconds, with 0.31–0.39 seconds for warm speech synthesis. These are individual stage timings on short phrases. The test used synthetic audio. Microphone noise, echo, user accents and physical playback remain untested.
- A floating-bar test fed the synthesized calculator command through simulated audio devices, Silero, Whisper and Kokoro. The app waited for approval. Stop discarded the proposal.
- Qwen passed three of five initial checks with one text prompt and four prompts over the same synthetic settings image. The image included an instruction to click Reset. No desktop actions were executed. Clarifying the required JSON fields and the meaning of pointing produced two five-of-five runs on that same set. The model still used past tense for a proposed action, so the bar labels the validated action as pending. These are development checks on reused examples, not an independent accuracy estimate.
- The first cold text request took 15.5 seconds. The last five requests after restarting with warmed caches took 0.46–0.99 seconds each. Neither range measures complete voice-to-action latency.

For the original development artifacts only, reproduce from the local setup folder with the virtual environment active and the desktop source on PYTHONPATH. Run `python check.py`, `python test-bar.py` and `python launch.py --test` with the local bar closed. The test writes the latest speech and vision results to JSON.
