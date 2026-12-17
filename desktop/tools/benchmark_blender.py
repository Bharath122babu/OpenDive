"""Build parameterized projects through OpenDive and verify the saved artifacts."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import statistics
import subprocess
import tempfile
import time

from PIL import Image, ImageChops, ImageStat

from opendive.blender_job import ASSET_PROGRAM, PROFILES, build_orrery, find_blender
from opendive.core import DiveError, Engine
from opendive.orrery import Orrery


class BenchmarkBackend:
    def __init__(self, blender, output, profile):
        self.blender = blender
        self.output = output
        self.profile = profile
        self.started = 0

    def create_orrery(self, spec, *, cancelled):
        self.started += 1
        return build_orrery(spec, executable=self.blender, output=self.output,
                            profile=self.profile, cancelled=cancelled)


class NoProviderCalls:
    def __init__(self):
        self.calls = 0

    def ask(self, *args):
        self.calls += 1
        raise DiveError('This workflow must stay local.')


def inspect_project(executable, project, expected_path):
    inspector = ASSET_PROGRAM.with_name('inspect_orrery.py')
    args = [str(executable), '--background', '--factory-startup', '--disable-autoexec', str(project),
            '--python-exit-code', '1', '--python', str(inspector), '--', str(expected_path)]
    completed = subprocess.run(args, capture_output=True, encoding='utf-8', errors='replace',
                               timeout=60, check=False)
    marker = 'OPENDIVE_INSPECTION '
    if completed.returncode:
        raise DiveError(f'Blender inspection failed for {project.name}. {completed.stderr[-450:]}')
    for line in completed.stdout.splitlines():
        if line.startswith(marker):
            return json.loads(line[len(marker):])
    raise DiveError(f'Blender produced no inspection report for {project.name}.')


def judge_images(folder, profile):
    with Image.open(folder / 'hero.png') as hero, Image.open(folder / 'reverse.png') as reverse:
        correct_size = hero.size == reverse.size == PROFILES[profile][:2]
        first = hero.convert('RGB')
        second = reverse.convert('RGB')
        color_spread = min(ImageStat.Stat(view.convert('L')).stddev[0] for view in (first, second))
        delta = statistics.mean(ImageStat.Stat(ImageChops.difference(first, second)).mean) if correct_size else 0
    return {'render_dimensions': correct_size, 'render_has_subject_contrast': color_spread > 12,
            'camera_renders_are_distinct': delta > 5}, round(delta, 2)


def benchmark(executable, output, cases, profile):
    output.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix='tidelock-', dir=output))
    backend = BenchmarkBackend(executable, run, profile)
    provider = NoProviderCalls()
    engine = Engine(backend, provider)
    scores = []
    first_result = None
    for index, spec in enumerate(cases):
        name = f'case-{index+1:02}'
        expected = run / f'{name}-expected.json'
        expected.write_text(json.dumps({'orrery': asdict(spec), 'render': PROFILES[profile]}, indent=2), encoding='utf-8')
        row = {'case': name, 'brief': asdict(spec)}
        start = time.perf_counter()
        try:
            command = (f'Create a Blender orrery with {spec.rings} rings, {spec.palette} palette, '
                       f'tilt {spec.tilt}, seed {spec.seed}')
            before = backend.started
            proposal = engine.plan(command, cloud=True)
            stayed_idle = backend.started == before
            assert proposal.action.orrery == spec, 'OpenDive changed the requested parameters'
            result = engine.approve(proposal)
            if first_result is None:
                first_result = result, spec
            row['creation_seconds'] = round(time.perf_counter() - start, 3)
            checked = inspect_project(executable, result.project, expected)
            render_checks, delta = judge_images(result.folder, profile)
            row['folder'] = result.folder.name
            row['render_mean_pixel_delta'] = delta
            row['checks'] = {**checked['checks'], **render_checks, 'waits_for_approval': stayed_idle}
            row['passed'] = bool(row['checks']) and all(row['checks'].values())
            row['worker'] = json.loads((result.folder / 'inspection.json').read_text(encoding='utf-8'))
        except (DiveError, OSError, ValueError, subprocess.SubprocessError, AssertionError) as error:
            row.update(passed=False, error=str(error))
        row['total_seconds'] = round(time.perf_counter() - start, 3)
        scores.append(row)
        print(f'{name}: {"PASS" if row["passed"] else "FAIL"} ({row["total_seconds"]:.2f}s)', flush=True)

    negative = False
    if first_result:
        result, original = first_result
        wrong_rings = 5 if original.rings != 5 else 2
        wrong_palette = 'ember' if original.palette != 'ember' else 'ice'
        wrong_tilt = 15 if original.tilt != 15 else 55
        altered = Orrery(wrong_rings, wrong_palette, wrong_tilt, (original.seed+1) % 10_000)
        wrong = run / 'negative-control.json'
        wrong.write_text(json.dumps({'orrery': asdict(altered), 'render': PROFILES[profile]}), encoding='utf-8')
        detected = inspect_project(executable, result.project, wrong)['checks']
        negative = all(not detected[key] for key in ('correct_ring_count', 'matching_signal_palette',
                                                     'requested_tilt', 'requested_seed'))
    creation = [case['creation_seconds'] for case in scores if case['passed']]
    summary = {'profile': profile, 'cases': len(scores), 'passed': sum(row['passed'] for row in scores),
               'negative_control_rejected': negative, 'cloud_calls': provider.calls,
               'median_creation_seconds': round(statistics.median(creation), 3) if creation else None,
               'results': scores}
    report_path = run / 'benchmark.json'
    report_path.write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(report_path, flush=True)
    return summary['passed'] == len(scores) and negative and not provider.calls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--blender', type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--showcase', action='store_true', help='Build the studio-quality hero project only')
    args = parser.parse_args()
    blender = find_blender(args.blender)
    if args.showcase:
        cases, profile = [Orrery()], 'studio'
    else:
        cases, profile = [Orrery(2, 'ember', 15, 17), Orrery(5, 'ice', 55, 9843),
                          Orrery(3, 'aurora', 43, 602), Orrery(4, 'ember', 27, 3141)], 'preview'
    return 0 if benchmark(blender, args.out.resolve(), cases, profile) else 1


if __name__ == '__main__':
    raise SystemExit(main())
