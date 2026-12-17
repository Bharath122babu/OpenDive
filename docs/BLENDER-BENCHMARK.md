# Tidelock Blender benchmark

Tidelock is an original animated exoplanet orrery. OpenDive can assemble it from a typed request, save an editable `.blend`, and render two camera views. Ring count, palette, tilt, and seed are selectable. The project contains separate ring meshes, moons and emitters, two cameras, studio lighting, procedural planet shading, and a six-second animation. It opens on the hero camera with its materials available for editing.

OpenAI published about two minutes per task on OSWorld 2.1 for Skydive, compared with about eleven minutes with the same model in its earlier computer-use product. That is an aggregate desktop-workflow result. The OSWorld release pins 108 tasks and distributes its task implementations through a gated dataset. BlenderWorld is a separate 3D benchmark that evaluates saved projects and renders against criteria specific to each task. Tidelock borrows the artifact inspection and multi-view approach. It measures OpenDive’s built-in Blender workflow, so its timings cannot establish an OSWorld score or a head-to-head speed advantage. [OpenAI’s result](https://openai.com/index/meet-skydive/) · [OSWorld 2.1 release](https://github.com/xlang-ai/OSWorld-V2/releases/tag/osworld-v2.1) · [BlenderWorld paper](https://arxiv.org/abs/2610.23986)

## Use in OpenDive

1. Start OpenDive on a machine with Blender. If it is outside the standard install folders, pass `--blender` with the executable path.
2. Choose **Type** and prepare `Create a Blender orrery with 5 rings, ice palette, tilt 55, seed 9843`.
3. Approve the project creation. When the preview appears, select **Open project** to edit the saved file.

The default destination is `Documents/OpenDive/Blender`. Use `--blender-output` to select another directory. Each successful run gets its own folder with `Tidelock.blend`, `hero.png`, `reverse.png`, and `inspection.json`. Stop cancels the Blender process and discards incomplete output. OpenDive calls Blender’s background Python interface with a packaged scene builder and bounded settings. This route uses zero model calls and leaves existing Blender documents untouched. [Blender command-line rendering](https://docs.blender.org/manual/en/latest/advanced/command_line/render.html)

## What the benchmark checks

The benchmark uses the same approval engine and Blender builder as the desktop app. It then launches a fresh Blender process, opens the saved project with script auto-execution disabled, and checks the scene against the original input. Checks include ring count and mesh closure, spacing, tilt, seed, actual emission color, evaluated animation, camera framing, and external asset independence. It also checks both PNGs for the requested dimensions, image contrast, and distinct views. A negative control deliberately supplies the wrong ring count, palette, tilt, and seed and requires the checker to reject all four. Image contrast and different cameras serve as sanity checks. They do not score visual quality.

| Windows run | Verified cases | Creation, including two renders | Including independent inspection | Model calls |
|---|---:|---:|---:|---:|
| Four 640 × 480 parameter variants | 4/4 | 4.25 s median | 4.81 s median | 0 |
| One 1440 × 1080 showcase project | 1/1 | 12.79 s | 13.40 s | 0 |

Both negative controls were rejected. These runs used Blender 4.5.18 LTS and Cycles on an RTX 4070 Laptop GPU. Creation time includes a fresh Blender process and verification after reopening the `.blend` in that process. The independent inspection column additionally includes a second Blender process. Timing excludes installation, human approval time, and the optional MP4. [Benchmark measurements](evidence/blender-benchmark.json) · [Desktop approval and cancellation](evidence/blender-ui.json)

## Reproduce

From `desktop/` in OpenDive’s Python environment:

```powershell
$env:PYTHONPATH = '.'
python tools/benchmark_blender.py --out .\benchmark-results
python tools/benchmark_blender.py --out .\showcase --showcase
python tests/blender_ui_smoke.py
```

For an MP4 from the saved project, pass the desired new output filename after `--`:

```powershell
blender --background --disable-autoexec .\Tidelock.blend --python opendive\blender_assets\render_motion.py -- .\Tidelock-motion.mp4
```
