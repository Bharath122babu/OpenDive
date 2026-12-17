"""Run identical synthetic Notepad and Blender briefs through local and optional model routes."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time

from opendive.blender_job import find_blender
from opendive.core import DiveError, Engine
from opendive.native import Desktop
from opendive.providers import Config, Provider
from opendive.workflows import MeshExport, Note, fingerprint


def make_fixture(blender, source):
    program = f'''
import bpy
from math import radians
housing = bpy.data.objects["Cube"]
housing.name = "Original Housing"
housing.location = (0.2, -0.4, 1.2)
housing.scale = (1.2, 0.8, 1.4)
bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=1.4, depth=0.6, location=(3.2, -2, 4))
bracket = bpy.context.object
bracket.name = "Mounting Collar"
bracket.rotation_euler = (radians(30), 0, radians(10))
bracket.modifiers.new(name="Edge bevel", type="BEVEL").width = 0.06
parent = bpy.data.objects.new("Collar hinge", None)
bpy.context.collection.objects.link(parent)
bracket.parent = parent
parent.keyframe_insert(data_path="rotation_euler", frame=1)
parent.rotation_euler.z = radians(36)
parent.keyframe_insert(data_path="rotation_euler", frame=19)
bpy.context.scene.frame_set(19)
bpy.ops.wm.save_as_mainfile(filepath={str(source)!r})
'''
    subprocess.run([str(blender), '--background', '--factory-startup', '--disable-autoexec',
                    '--python-exit-code', '1', '--python-expr', program],
                   check=True, stdout=subprocess.DEVNULL, timeout=30)


def cases(source):
    for index, text in enumerate(('Café ✓ 🚀', 'Delivery at 5:30, gate B.')):
        name = f'brief-{index + 1}.txt'
        yield (
            f'note-{index + 1}', Note(text, name),
            f'Open Notepad, type {text}, and save it as {name}',
            f'Please use Notepad to create a new text file called {name}. Its entire content should be: “{text}”',
        )
    for index, (old, new) in enumerate((('Original Housing', 'Revised Housing'), ('Mounting Collar', 'Outer Collar'))):
        yield (
            f'mesh-{index + 1}', MeshExport(str(source), old, new),
            f'Open Blender project "{source}", rename object "{old}" to "{new}", and export GLB',
            f'In an editable copy of this Blender project: "{source}", call the mesh "{old}" by '
            f'the new name "{new}" and give me a static GLB of that mesh.',
        )


def run(label, folder, source, blender, provider):
    rows = []
    original = fingerprint(source, lambda: False)
    for case_id, expected, canonical, paraphrase in cases(source):
        output = folder / case_id
        engine = Engine(Desktop(blender=blender, blender_output=output,
                                notes_output=output), provider)
        row = {'case': case_id, 'passed': False}
        started = time.perf_counter()
        before = provider.usage.calls if provider else 0
        try:
            proposal = engine.plan(paraphrase if provider else canonical,
                                   cloud=bool(provider), workflow_cloud=bool(provider))
            if not proposal.workflow or proposal.workflow.spec != expected or output.exists():
                raise DiveError('Prepared workflow differs from the expected action or wrote before approval.')
            row['prepare_seconds'] = round(time.perf_counter() - started, 3)
            row['approvals'] = 1
            result = engine.approve(proposal)
            if isinstance(expected, Note):
                row['passed'] = result.path.read_text(encoding='utf-8-sig') == expected.text
            else:
                checks = json.loads((result.path / 'inspection.json').read_text(encoding='utf-8'))['checks']
                row['passed'] = all(checks.values()) and fingerprint(source, lambda: False) == original
                row['checks'] = checks
            row['output'] = str(result.path.relative_to(folder))
        except DiveError as error:
            row['error'] = str(error)
        row['calls'] = provider.usage.calls - before if provider else 0
        row['seconds'] = round(time.perf_counter() - started, 3)
        rows.append(row)

    successes = [row for row in rows if row['passed']]
    cost = (provider.estimated_known_usd() if provider and provider.usage.unknown_usage == 0 else None)
    if provider is None or provider.cfg.url().startswith('http:'):
        cost = 0.0
    return {
        'route': label, 'verified': len(successes), 'cases': len(rows),
        'median_success_seconds': statistics.median(row['seconds'] for row in successes) if successes else None,
        'usage': asdict(provider.usage) if provider else {'calls': 0},
        'estimated_api_usd': cost,
        'estimated_api_usd_per_verified_job': cost / len(successes) if cost is not None and successes else None,
        'rows': rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--blender', type=Path)
    parser.add_argument('--config', type=Path, action='append', default=[])
    parser.add_argument('--allow-remote', action='store_true', help='Send synthetic text prompts to configured remote APIs')
    args = parser.parse_args()
    if sys.platform != 'win32':
        parser.error('The benchmark requires desktop access on Windows 11.')
    configs = [Config(**json.loads(path.read_text(encoding='utf-8'))) for path in args.config]
    if any(cfg.url().startswith('https:') for cfg in configs) and not args.allow_remote:
        parser.error('Use --allow-remote to send the synthetic briefs to a hosted provider.')
    blender = find_blender(args.blender)
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    source = output / 'Workflow fixture.blend'
    make_fixture(blender, source)
    runs = [run('local commands', output / 'local', source, blender, None)]
    for index, config in enumerate(configs, 1):
        provider = Provider(config)
        try:
            runs.append(run(config.model, output / f'model-{index}', source, blender, provider))
        finally:
            provider.close()
    summary = {'source': source.name, 'automated_approvals': True, 'runs': runs}
    (output / 'benchmark.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
