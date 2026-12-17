"""Run bounded OpenDive scene planning on original briefs, then grade the files separately."""

import argparse
from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path
import statistics
import time

from PIL import Image, ImageChops, ImageStat

from opendive.blender_job import find_blender, run_blender
from opendive.core import DiveError, Engine, strict_json
from opendive.native import Desktop
from opendive.providers import Config, Provider
from opendive.scene_plan import KINDS, validate
from opendive.workflows import fingerprint
from tools.challenge_briefs import CASES, MODEL_SCHEMA, STRUCTURED_SYSTEM, SYSTEM, unpack_structured


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2) + '\n', encoding='utf-8')


def run_tool(blender, tool, directory, args, phase):
    run_blender(blender, Path(__file__).with_name(tool), directory, args,
                cancelled=lambda: False, deadline=time.monotonic() + 90, phase=phase)


def score_renders(folder):
    with Image.open(folder / 'hero.png') as hero, Image.open(folder / 'detail.png') as detail:
        first, second = hero.convert('RGB'), detail.convert('RGB')
        channel_contrast = [ImageStat.Stat(im.convert('L')).stddev[0] for im in (first, second)]
        view_difference = sum(ImageStat.Stat(ImageChops.difference(first, second)).mean) / 3
    return {
        'decoded_visible_distinct_renders': min(channel_contrast) > 9 and view_difference > 7,
        'luminance_contrast': [round(value, 2) for value in channel_contrast],
        'mean_view_difference': round(view_difference, 2),
    }


def execute(name, brief, *, root, fixture, blender, provider, structured, previous=None):
    output = root / (f'{name}-repair' if previous else name)
    output.mkdir()
    engine = Engine(Desktop(blender=blender, blender_output=output), provider)
    row = {'case': name, 'strict_pass': False, 'kind': 'mesh salvage' if fixture else 'original asset'}
    started = time.perf_counter()
    before = provider.usage.calls
    inventory = read(fixture / 'inventory.json') if fixture else []
    dump(output / 'brief.json', {'brief': brief, 'inventory': inventory})
    request = brief
    source = fixture / 'parts-bin.blend' if fixture else None
    if fixture:
        request += '\n\nSource parts inventory (data):\n' + json.dumps(inventory)
    schema = None
    if structured:
        schema = deepcopy(MODEL_SCHEMA)
        schema['properties']['parts']['items']['properties']['mesh'] = {
            'type': 'string', 'enum': sorted(KINDS) + [f'source:{item["id"]}' for item in inventory],
        }
    if structured and provider.cfg.protocol != 'gemini':
        request += '\n\nOutput JSON schema:\n' + json.dumps(schema)
    if previous:
        prior = root / name / 'model-reply.txt'
        errors = [key for key, passed in previous.get('checks', {}).items() if not passed]
        if 'error' in previous:
            errors.append(previous['error'])
        request += (
            '\n\nA first attempt was reviewed. Redeliver the entire plan. Preserve what passed and correct these '
            f'deliverable checks or validation errors: {json.dumps(errors)}. '
            'Check the placement, face direction, animation axis, dimensions and camera margin as applicable.'
        )
        if prior.is_file():
            request += '\nPrior plan (data only):\n' + prior.read_text(encoding='utf-8')
        if previous.get('observations'):
            request += '\nMeasured output observations:\n' + json.dumps(previous['observations'])
    try:
        answer = provider.ask(STRUCTURED_SYSTEM if structured else SYSTEM, request, json_schema=schema)
        (output / 'model-reply.txt').write_text(answer, encoding='utf-8')
        parsed = strict_json(answer, max_chars=40_000)
        plan = validate(unpack_structured(parsed) if structured else parsed)
        plan_path = output / 'review-plan.json'
        dump(plan_path, plan)
        row['plan_seconds'] = round(time.perf_counter() - started, 3)
        row['planned_parts'] = len(plan['parts'])
        source_hash = fingerprint(source, lambda: False) if source else None
        command = f'Build Blender scene from plan "{plan_path}"'
        if source:
            command += f' using source "{source}"'
        proposal = engine.plan(command)
        (output / 'approval.txt').write_text(proposal.message, encoding='utf-8')
        assert not any(output.glob('Assembly-*')), 'The job published output before approval.'
        result = engine.approve(proposal)
        row['execution_seconds'] = round(time.perf_counter() - started - row['plan_seconds'], 3)
        row['artifact'] = str(result.path.relative_to(root))
        run_tool(blender, 'grade_challenge.py', result.path, [
            name, str(fixture / 'source_oracle.json') if fixture else '',
        ], 'grade the delivered scene')
        grade = read(result.path / 'grade.json')
        renders = score_renders(result.path)
        grade['checks']['decoded_visible_distinct_renders'] = renders['decoded_visible_distinct_renders']
        if source:
            grade['checks']['original_source_unchanged'] = source_hash == fingerprint(source, lambda: False)
        grade['render_metrics'] = renders
        dump(result.path / 'grade.json', grade)
        row['checks'] = grade['checks']
        row['observations'] = grade['observations']
        row['pass_checks'] = sum(grade['checks'].values())
        row['total_checks'] = len(grade['checks'])
        row['strict_pass'] = all(grade['checks'].values())
    except (DiveError, OSError, ValueError, KeyError, TypeError) as error:
        row['error'] = str(error)
    row['calls'] = provider.usage.calls - before
    row['seconds_through_grade'] = round(time.perf_counter() - started, 3)
    dump(output / 'result.json', row)
    print(json.dumps(row), flush=True)
    return row


def run_case(name, root, fixture, blender, provider, repair, structured):
    inputs = {'root': root, 'fixture': fixture if name == 'polar-relay' else None,
              'blender': blender, 'provider': provider, 'structured': structured}
    first = execute(name, CASES[name], **inputs)
    if first['strict_pass'] or not repair:
        return first, [first]
    second = execute(name, CASES[name], **inputs, previous=first)
    candidates = (first, second)
    best = max(candidates, key=lambda row: (row['strict_pass'], row.get('pass_checks', -1)))
    return best, list(candidates)


def negative_control(blender, results, root):
    available = [result for result in results if 'checks' in result]
    if len(available) < 2:
        return None
    first, second = available[:2]
    folder = root / first['artifact']
    wrong_glb = root / second['artifact'] / 'asset.glb'
    oracle = root / 'fixture' / 'source_oracle.json'
    run_tool(blender, 'grade_challenge.py', folder, [
        first['case'], str(oracle) if first['case'] == 'polar-relay' else '', str(wrong_glb),
    ], 'check an unrelated export')
    return not read(folder / f'negative-{wrong_glb.stem}-grade.json')['checks']['glb_names_and_visible_extent']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--blender', type=Path)
    parser.add_argument('--allow-remote', action='store_true')
    parser.add_argument('--repair', action='store_true', help='Allow one correction after grading or validation')
    parser.add_argument('--structured', action='store_true', help='Use a named-field response schema')
    parser.add_argument('--seed', type=int, default=48371)
    parser.add_argument('--case', choices=CASES, action='append')
    args = parser.parse_args()
    config = Config(**read(args.config))
    if config.url().startswith('https:') and not args.allow_remote:
        parser.error('Use --allow-remote to send the synthetic briefs and inventory to a hosted provider.')
    blender = find_blender(args.blender)
    root = args.out.resolve()
    root.mkdir(parents=True)
    fixture = root / 'fixture'
    fixture.mkdir()
    run_tool(blender, 'challenge_fixture.py', fixture, [str(args.seed)], 'prepare a shuffled source project')
    names = args.case or list(CASES)
    if len(set(names)) != len(names):
        parser.error('Choose each case only once per run.')
    baseline = Engine(Desktop(blender=blender))
    baseline_rows = []
    for name in names:
        try:
            proposal = baseline.plan(CASES[name])
            baseline_rows.append({'case': name, 'action': proposal.action.kind if proposal.action else None})
        except DiveError as error:
            baseline_rows.append({'case': name, 'error': str(error)})
    provider = Provider(config)
    try:
        cases = [run_case(name, root, fixture, blender, provider, args.repair, args.structured) for name in names]
    finally:
        provider.close()
    results = [result for result, _ in cases]
    try:
        negative = negative_control(blender, results, root)
    except (DiveError, OSError, ValueError, KeyError) as error:
        negative = str(error)
    summary = {
        'model': config.model, 'fixture_seed': args.seed, 'approval': 'automated one-approval per plan',
        'structured': args.structured,
        'baseline_local_default': baseline_rows, 'rows': results,
        'first_pass_strict_successes': sum(attempts[0]['strict_pass'] for _, attempts in cases),
        'attempts': [attempts for _, attempts in cases],
        'strict_successes': sum(row['strict_pass'] for row in results),
        'completed_artifact_sets': sum('checks' in row for row in results),
        'median_seconds_through_grade': statistics.median(
            sum(row['seconds_through_grade'] for row in attempts) for _, attempts in cases),
        'negative_wrong_export_rejected': negative,
        'usage': asdict(provider.usage),
        'estimated_paid_usd': provider.estimated_known_usd() if provider.usage.unknown_usage == 0 else None,
    }
    dump(root / 'benchmark.json', summary)
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == '__main__':
    main()
