# Complex Blender challenge benchmark

Three original briefs exercise asset creation, reconstruction from an unfamiliar parts bin, animation, composition and export. Each candidate delivers an editable Blender file, a static GLB at the requested frame, and two rendered views. OpenDive executes an allowlisted scene plan through its normal review and approval engine on Windows. The model writes a fresh plan for each brief. It receives the synthetic text and, for Polar Relay, a description of the shuffled Blender parts. The reference solution and grader are withheld during initial planning.

| Brief | Work required | Best strict submission across the tested configurations |
|---|---|---:|
| Polar Relay | Reuse four distinct source meshes from a shuffled bin, assemble and animate an exploded rescue drone, and return the parts to their starting positions. | 15/15, Gemini 3.1 Flash-Lite compact plan |
| Cryogate | Build a vertical transit gate with an empty aperture, eight evenly spaced cyan beacons, supports, pedestals, ramps, and an inner ring that spins about the gate's normal. | 13/13, Gemini 3.5 Flash-Lite after one revision |
| Nereid Lab | Build a modular seabed laboratory with mounted lamps and connecting tubes. Animate a survey pod that travels three meters along the front and returns. | 13/13, Gemini 3.1 Flash-Lite named-field plan after one revision |

## Whole-suite results

The initial local command router handled **0/3** natural-language briefs. The experimental benchmark then used a model to write a bounded assembly plan and submitted it to the existing approval engine. Each plan used one automated approval. In the revision experiment, a failed first attempt could receive one correction request with the validation error or failed check names. Later runs also supplied measured observations such as the hero's screen-space bounds and the pod's sampled positions.

| Configuration | Complete artifact sets | Strict first pass | Strict with up to one revision |
|---|---:|---:|---:|
| Gemini 3.1 Flash-Lite, compact plan, minimal thinking | 3/3 | 1/3 | 1/3 |
| Gemini 3.5 Flash-Lite, compact plan, low thinking | 2/3 | 0/3 | 1/3 |
| Gemini 3.1 Flash-Lite, named fields, low thinking | 3/3 | 0/3 | 1/3 |
| Local Qwen3-VL 2B Instruct Q4_K_M, compact plan, 45-second read timeout | 0/3 | 0/3 | One attempt per brief |

The most complete individual artifacts came from different runs. The compact 3.1 run used five model calls, an estimated **$0.00926** at paid list prices, and took **10.92 seconds median** through grading with automated review. The compact 3.5 run included an HTTP 503, so usage was incomplete. The named-field run's per-task evidence was recovered after a grading report filename changed while it was running. Its aggregate token cost is unavailable. On the local 2B profile two responses hit the output limit and one returned an invalid camera layout. [Compact 3.1 evidence](evidence/challenge-compact-31.json) · [Compact 3.5 evidence](evidence/challenge-compact-35.json) · [Named-field evidence](evidence/challenge-structured-31.json) · [Local model evidence](evidence/challenge-qwen.json) · [Google pricing](https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite)

## What was verified

An independent Blender process reopened the editable project, sampled the animation, and reimported the GLB. It checked source-mesh identity, physical layout, motion, camera framing, palette properties, and the export's object names and transforms. The pilot exposed a clipped render despite visible object centers. The scored runs check whether the full hero geometry fits. The evaluator rejected both an unrelated GLB and a GLB with the correct object names exported at the wrong animation frame. [Wrong-frame result](evidence/challenge-wrong-frame.json)

With a second shuffled parts bin, the compact planner invented mesh identifiers and both attempts stopped before publishing. The named-field schema now constrains mesh references to the actual inventory. The rerun on the second bin passed **15/15** on its first attempt in **9.70 seconds**, including grading. The compact and named-field runs also used different thinking settings. [Second-bin compact result](evidence/challenge-heldout-relay.json) · [Second-bin constrained result](evidence/challenge-heldout-grounded.json)

The rendering checks cover usable images and framing. Art quality still needs human review. These are three synthetic tasks on one Windows machine with a bounded Blender executor. For comparison, OpenAI reports Skydive results on the broader OSWorld 2.1 desktop suite, and BlenderWorld evaluates 223 varied briefs with more extensive reference-driven grading. A head-to-head requires shared tasks, allowed tools, inputs, and scoring rules. [OpenAI Skydive benchmark](https://openai.com/index/meet-skydive/) · [BlenderWorld](https://blenderworld.github.io/)

## Reproduce on Windows

From `desktop/`, configure the Gemini key in the launching environment and run the benchmark. It sends synthetic text and the generated stock inventory. The Blender source and outputs stay local.

```powershell
python -m tools.benchmark_challenges --config config/gemini-scene.example.json --allow-remote --out .\challenge-results
python -m tools.benchmark_challenges --config config/gemini-scene.example.json --allow-remote --repair --structured --out .\challenge-revision-results
```

The output includes each brief, model reply, reviewed plan, renders and individual checks. [Workflow commands](WORKFLOWS.md)
