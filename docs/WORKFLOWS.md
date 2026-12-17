# Verified workflows

OpenDive shows the text, paths and requested changes for each supported workflow before approval. A job publishes its result after checking the saved files. Stop cancels in-progress work and removes the staged output. A file that was already published remains available.

## Notepad on Windows 11

Choose **Type** and enter `Open Notepad, type Café ✓, and save it as notes.txt`. Select **Prepare**, review the destination and choose **Approve workflow**.

OpenDive opens a uniquely named temporary tab in Windows 11 Notepad, verifies that tab through UI Automation, enters the text, invokes Save, and reads the file back independently. It publishes the verified file under `Documents/OpenDive/Notes` by default. Use `--notes-output PATH` to choose a different folder. The workflow accepts one line of printable text and a new `.txt` filename. Earlier Notepad versions may lack the required tab, editor, and Save controls. If interrupted while Notepad is open, a temporary tab may remain in the app.

## Edit an existing Blender mesh

Choose **Type** and enter the full request with the current and new object names.

```text
Open Blender project "C:\Projects\Housing.blend", rename object "Old Housing" to "New Housing", and export GLB
```

Select **Prepare** and **Approve workflow**. OpenDive checks the source fingerprint, creates an editable `edited.blend` copy, and exports the approved mesh as a static `mesh.glb` using the saved scene frame. The input must contain an editable, visible mesh with faces in the active view layer. The original file is read-only for this operation. The result folder also contains `inspection.json`.

A second Blender process opens the saved copy and imports the GLB. It checks the renamed object, scene object inventory, frame, and exported mesh geometry using triangle count, world-space bounds and surface measurements. The GLB check covers geometry. Appearance after export depends on Blender's glTF material support. The default output folder is `Documents/OpenDive/Blender`. Set `--blender-output PATH` or `--blender PATH` to override the defaults. [Blender glTF exporter documentation](https://docs.blender.org/api/4.5/bpy.ops.export_scene.html)

## Assemble a Blender scene

Enter `Build Blender scene from plan "C:\Projects\plan.json"` for a standalone plan. Review the destination and choose **Approve workflow**.

[Complex challenges](CHALLENGE-BENCHMARK.md) run separately from the assistant.

## Natural phrasing

Exact workflow commands bypass the model. To interpret a paraphrased request for a Notepad note or mesh rename, open **Options** and enable **Use model for other requests** and **Interpret file workflows from text**. Include the exact text and filename or the full path and object names. The model receives that typed request. Files and screenshots stay local in this mode. OpenDive checks the returned values against the original request and asks for approval before running the local workflow.

## Windows results

The final run used one Windows 11 machine and Blender 4.5.18 LTS. The four synthetic tasks covered two notes and two Blender meshes, including an animated parent and a bevel modifier. The two model routes interpreted paraphrases using the same executor and verifier as the exact local commands. Each successful task used one automated approval.

| Route | Verified | Median time through verification | Model requests | Estimated API cost per verified job |
|---|---:|---:|---:|---:|
| Exact local commands | 4/4 | 2.26 s | 0 | $0 |
| Qwen3-VL 2B Instruct Q4_K_M via local llama.cpp | 4/4 | 2.67 s | 4 local | $0 in API fees |
| Gemini 3.1 Flash-Lite | 4/4 | 3.08 s | 4 hosted | $0.000128 at list prices |

Earlier runs surfaced a model-supplied field mismatch and an intermittent Windows accessibility failure. The final run followed changes to handle equivalent Windows path spellings and transient Notepad controls. The sample is small and the measurements exclude human review and server startup. [Final benchmark data](evidence/workflow-windows-benchmark.json) · [Google API pricing](https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite) · [Approval-panel checks](evidence/workflow-windows-ui.json)

On a separate two-mesh fixture, both OpenDive and scripted Blender MCP add-on handlers passed the file checks. The peer run called its inspection, Blender Python, and export handlers directly in the Blender process. The results cover that controlled operation without MCP transport or agent planning. The existing Tidelock project also passed an extra check when exporting a renamed animated ring at frame 24. [Blender MCP revision](https://github.com/ahujasid/mcp-for-blender/tree/4cae3ff6fd797c89a04a954a27f837d7dbcebc78) · [Add-on results](evidence/workflow-blender-mcp.json) · [Tidelock export inspection](evidence/workflow-tidelock-export.json)

## Reproduce the benchmark

From `desktop/`, use PowerShell in the installed environment. The benchmark creates two notes and renames and exports two meshes from a generated Blender project. It compares exact local commands with paraphrases for optional models. It times the approved workflow through file verification and uses automated approvals, so the results exclude human review time.

```powershell
python -m tools.benchmark_workflows --out .\workflow-results
python -m tools.benchmark_workflows --out .\workflow-model-results --config config\gemini-flash-lite.example.json --allow-remote
$env:PYTHONPATH = '.'
python tests\workflow_ui_smoke.py
```

To test a local model, pass a compatible server configuration with `--config`. Use a fresh output directory for each run. If you set input and output prices in the provider configuration, the report can estimate API cost per verified job using the recorded tokens.
