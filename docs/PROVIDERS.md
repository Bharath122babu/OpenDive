# Provider configuration

OpenDive separates the model identifier and endpoint from its interaction runtime. Choose a compatible model and protocol; an arbitrary API with an unknown wire format is not automatically supported.

| Protocol setting | Request family | Included template(s) |
|---|---|---|
| `openai` | Chat Completions | `openai`, `openrouter`, `ollama`, `lm-studio` |
| `responses` | Responses | `responses` |
| `anthropic` | Messages | `anthropic` |
| `gemini` | generateContent | `gemini`, `gemini-flash-lite`, `gemini-scene` |

All templates live in `desktop/config/` and end in `.example.json`. All four protocols have loopback coverage. The `gemini-flash-lite` preset has also been exercised against Google's live API with generated screenshots. For Ollama or LM Studio, start the compatible local server independently and use its actual model ID and endpoint. Select a model that can return the required JSON envelope, and set `vision` to `false` for a text-only model.

## Configuration

Copy the appropriate template to `config/my-provider.json` from the `desktop/` directory. Replace `YOUR_MODEL_ID`, and configure the credential environment variable named by `key_env`. Do not put keys into JSON files or commit them to source control. HTTPS endpoints require a credential; HTTP is restricted to localhost/loopback. Use endpoints you trust, since their retention and billing policies apply to requests they receive.

The following optional limits are enforced by the current adapter:

| Field | Default | Meaning |
|---|---:|---|
| `max_output` | 512 | Requested output tokens per call |
| `max_calls` | 12 | Request attempts per process session |
| `max_image_bytes` | 500,000 | Encoded image bytes per request |
| `max_session_image_bytes` | 3,000,000 | Cumulative encoded image bytes |
| `max_session_request_bytes` | 6,000,000 | Serialized JSON request-body bytes |
| `max_session_output_tokens` | 6,144 | Cumulative reserved requested-output tokens |
| `max_input_chars` | 5,000 | System plus user text character limit |
| `read_timeout_seconds` | 15 | Response read timeout, configurable from 2 to 60 seconds |
| `vision` | true | Whether images may be sent |
| `input_usd_per_million` | unset | Optional known input-token price |
| `output_usd_per_million` | unset | Optional known output-token price |
| `gemini_thinking_level` | unset | Optional model-supported Gemini thinking level |
| `gemini_action_schema` | false | Request Gemini JSON constrained to the desktop response envelope |
| `gemini_media_resolution` | unset | Optional `low`, `medium` or `high` visual token setting for compatible Gemini models |
| `chat_json_mode` | false | Enable JSON object responses on compatible Chat Completions models and servers |
| `capture_max_edge` | 1280 | Longest edge of the model image, overridable with `--max-edge` |

For Chat Completions, `token_field` selects `max_tokens` or `max_completion_tokens` as required by the chosen model. Gemini permits a `{model}` placeholder in the configured endpoint. The adapter does not follow redirects or automatically retry/fallback. Session counters are in memory, not a persistent account-wide quota.

## Image configuration

Use `--max-edge 768` to reduce the longest encoded image dimension from its default 1280 pixels. The supported range is 320–1920. Smaller images may impair visual grounding. Local label lookup can use a 1280-pixel edge even when the provider configuration uses a smaller image. Use `--image-profile fast` to skip the additional PNG encoding pass. The default `adaptive` profile compares the two encoded sizes.

## Gemini Live

Install the Live extra from `desktop/`, set `GEMINI_API_KEY` in the launching environment, then enable the Live controls:

```powershell
python -m pip install '.[live]'
python -m opendive --gemini-live
```

Select **Type** and **Live** for a voice turn. On Windows, enable **Include reviewed window in Live** under **Options** first if you want to share the foreground window, then select **Live** and inspect the preview. Select **Talk live**, confirm, switch back to that window and speak at the tone. The app sends eight seconds of microphone audio and, if selected, up to one frame per second from the reviewed window. A focus or position change ends capture. Ctrl+Alt+Esc stops the turn while the reviewed window is in front. A window capture reflects any visible content covering its client area.

The default model is `gemini-4-live`. This uses a fresh WebSocket per voice turn, then plays the spoken reply. A request such as “Create a Blender orrery with three rings, ice palette, tilt thirty-five, seed two hundred and two” creates an OpenDive proposal for review. The project is built by the same local Blender workflow after approval. Google controls Live model access and free-tier limits for each project. [Gemini Live model and pricing](https://aistudio.google.com/docs/models/gemini-4-live) · [WebSocket protocol](https://aistudio.google.com/docs/live-api/get-started-websocket)

## Billing

Known input and output tokens are counted when returned by the API, including reported Gemini thinking tokens and reported usage on rejected responses. OpenRouter credits are recorded when the OpenRouter API reports `usage.cost`, with a separate count indicating how many results reported cost. The optional USD estimate uses the configured list prices. Check the provider dashboard for billing and quotas. See [performance](PERFORMANCE.md).
