# OpenDive floating bar

## What the video walkthroughs showed

| Reference | Observation | OpenDive design decision |
|---|---|---|
| Skydive | The launch stream shows a small Listening indicator while Gmail occupies the desktop. An independent Photoshop demo shows the same interaction pattern over a creative app. [OpenAI launch stream](https://www.youtube.com/watch?v=suIHOhNhgao&t=280s) · [Photoshop walkthrough](https://www.youtube.com/watch?v=nZ7w6HxRoNU&t=462s) | Keep the active route and Stop together at the top. Hide the OpenDive window while it captures or executes a visual action. |
| Opensky | The Windows video shows the active Gemini model and the microphone next to the request field in a compact dark bar. [Windows walkthrough](https://www.youtube.com/watch?v=e_Aj5m0U0Y4&t=326s) | Expose the active model when enabled. Group the provider and screenshot options in one place. |
| Freefall | The walkthrough explains the local safety gate and when actions require confirmation. [Freefall walkthrough](https://www.youtube.com/watch?v=S-rerxNoPdk&t=78s) | Give the reviewed action its own panel. Keep screenshot sharing and effect approval as separate actions. |

## What OpenDive implements

The always-on-top bar opens at the top center. Drag its two-tone waveform to move it. The animation indicates activity and does not measure microphone volume. Talk, Type and Stop stay together. The panel expands for transcripts, replies and approval. It hides during foreground capture. [Controls](USER-GUIDE.md)
