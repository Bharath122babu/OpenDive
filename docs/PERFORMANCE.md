# Performance and cost

OpenDive is designed to avoid inference when a local command or exact-label OCR can resolve a request. Its current optimization objective is reducing unnecessary requests and bounding work, not claiming universal speed superiority.

## Cost model

A supported local command requires no paid model call; local compute and electricity still have a cost. For model requests, known token cost is estimated as `(input_tokens × input_price + output_tokens × output_price) / 1,000,000`, with prices expressed in USD per million tokens. Session limits reserve the requested maximum output before dispatch and count encoded image bytes and the serialized JSON body. They do not represent a guaranteed dollar limit. Local model servers may have separate compute costs.

## Recorded benchmark

The included synthetic benchmark uses Python 3.13.5. Measurements below are from [the retained benchmark JSON](evidence/retest-benchmark.json), not a new benchmark performed during this documentation revision.

| Local operation | Samples | Median (ms) | p95 (ms) |
|---|---:|---:|---:|
| Application command parser | 5,000 | 0.00132 | 0.00145 |
| General local parser | 5,000 | 0.00178 | 0.00190 |
| Fast JPEG processing | 40 | 47.4494 | 51.44283 |
| Adaptive hash/resize/encode | 40 | 63.99358 | 71.08442 |
| Digest-only recheck | 40 | 4.73584 | 5.77526 |

| Image representation | Bytes |
|---|---:|
| Raw RGB | 6,220,800 |
| Fast JPEG | 197,232 |
| Adaptive selection (PNG) | 91,140 |

On this sample, adaptive encoding reduced encoded bytes by approximately 53.8% relative to fast JPEG. Fast encoding reduced median processing time by approximately 25.9% relative to adaptive encoding. Neither result implies an equivalent reduction in billed vision tokens or total task time. Actual screen content, hardware, model, network and application behavior will change outcomes.

## Reproduce

From `desktop/` after installation:

```sh
python tools/benchmark.py
```

For source-only execution set `PYTHONPATH=.` in the current shell. The benchmark is local and synthetic. It excludes OS application startup, user approval, remote inference and network latency. Visual actions also include two deliberate 1.5-second focus-switch delays. End-to-end success, latency and actual billed cost remain future evaluation targets.
