"""Validate and publish a bounded, editable Blender assembly plan."""

import json
import math
from pathlib import Path
import re
import tempfile
import time

from PIL import Image, ImageChops

from .core import DiveError
from .workflows import ReviewedWorkflow, SceneAssembly, WorkflowResult, fingerprint


KINDS = {'box', 'sphere', 'cylinder', 'cone', 'ring', 'beam'}
SCRIPT = Path(__file__).with_name('blender_assets') / 'apply_scene_plan.py'
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9 _.-]{0,39}')


def _vector(value, count, lower, upper):
    return isinstance(value, list) and len(value) == count and all(
        type(n) in (int, float) and lower <= n <= upper for n in value
    )


def _name(value):
    return isinstance(value, str) and NAME.fullmatch(value) is not None


def validate(plan):
    if not isinstance(plan, dict) or set(plan) != {'materials', 'parts', 'views', 'frame'}:
        raise DiveError('A scene plan needs materials, parts, views and frame.')
    materials, parts, views, frame = (plan[name] for name in ('materials', 'parts', 'views', 'frame'))
    if not isinstance(materials, dict) or not 1 <= len(materials) <= 14 or not all(
        _name(name) and _vector(values, 5, 0, 1) for name, values in materials.items()
    ):
        raise DiveError('Each material needs a short name and five values between 0 and 1.')
    if not isinstance(parts, list) or not 1 <= len(parts) <= 90 or type(frame) is not int or not 1 <= frame <= 96:
        raise DiveError('A scene plan supports 1–90 parts and a render frame between 1 and 96.')
    names = set()
    for part in parts:
        if not isinstance(part, list) or len(part) not in (6, 7):
            raise DiveError('Each part needs name, type, material, position, size and rotation.')
        name, kind, material, position, size, rotation = part[:6]
        if not _name(name) or name in names or not isinstance(kind, str) or not (
            kind in KINDS or kind.startswith('source:') and _name(kind[7:])
        ):
            raise DiveError('Each part needs a unique name and a supported primitive or source mesh.')
        if not isinstance(material, str) or material not in materials:
            raise DiveError(f'{name} uses an undeclared material. Use a key from the materials object.')
        if (not _vector(position, 3, -50, 50) or not _vector(size, 3, 0.025, 25)
                or not _vector(rotation, 3, -720, 720)):
            raise DiveError(f'{name} has an invalid position, size or rotation.')
        names.add(name)
        if len(part) == 7:
            keys = part[6]
            if not isinstance(keys, list) or not 2 <= len(keys) <= 12 or not all(
                isinstance(key, list) and len(key) == 3 and type(key[0]) is int and 1 <= key[0] <= 96
                and _vector(key[1], 3, -50, 50) and _vector(key[2], 3, -720, 720) for key in keys
            ) or sorted({key[0] for key in keys}) != [key[0] for key in keys]:
                raise DiveError('Keyframes need increasing frame numbers, positions and rotations.')
    if not isinstance(views, list) or len(views) != 2 or not all(
        isinstance(view, list) and len(view) == 3 and _vector(view[0], 3, -80, 80) and _vector(view[1], 3, -50, 50)
        and math.dist(*view[:2]) > 0.5 and type(view[2]) in (int, float) and 1 <= view[2] <= 60
        for view in views
    ) or views[0][0] == views[1][0]:
        raise DiveError('Supply two distinct camera positions with targets and orthographic widths.')
    return plan


def read_plan(plan_file):
    from .core import strict_json

    if not plan_file.is_absolute() or plan_file.suffix.lower() != '.json':
        raise DiveError('Provide the full path to a scene plan JSON file.')
    try:
        with plan_file.open(encoding='utf-8-sig') as stream:
            return validate(strict_json(stream.read(40_001), max_chars=40_000))
    except (OSError, UnicodeError) as error:
        raise DiveError(f'Could not read the scene plan. {error}') from error


def review(spec, *, blender_output, cancelled):
    plan_file = Path(spec.plan_file)
    source = Path(spec.source) if spec.source else None
    output = Path(blender_output or Path.home() / 'Documents' / 'OpenDive' / 'Blender').expanduser().resolve()
    plan = read_plan(plan_file)
    try:
        uses_source = any(part[1].startswith('source:') for part in plan['parts'])
        if uses_source and source is None:
            raise DiveError('This plan requires an existing Blender source project.')
        if source is not None:
            if not source.is_absolute() or source.suffix.lower() != '.blend':
                raise DiveError('Provide the full path to the Blender source project.')
            source = source.resolve(strict=True)
        digest = fingerprint(source, cancelled) if source else None
        edits = [f'{kind[7:]} → {name}' for name, kind, *_ in plan['parts'] if kind.startswith('source:')]
        message = (
            f'Build {len(plan["parts"])} planned parts with {len(plan["materials"])} materials. '
            f'Save the editable scene, two renders, and a GLB at frame {plan["frame"]}.\n\n'
            f'Plan reviewed from {plan_file}\n'
            + (f'Source copy from {source}\nMeshes: {", ".join(edits)}\n' if source else '')
            + f'Output under {output}'
        )
        snapshot = json.dumps(plan, indent=2) + '\n'
        return ReviewedWorkflow(SceneAssembly(snapshot, source), output, message, digest)
    except (OSError, UnicodeError) as error:
        raise DiveError(f'Could not read the scene plan or source. {error}') from error


def run(reviewed, *, executable=None, cancelled=lambda: False):
    from .blender_job import find_blender, run_blender

    blender = find_blender(executable)
    started = time.monotonic()
    plan, source = reviewed.spec.plan_json, reviewed.spec.source
    root = reviewed.path
    try:
        if source and fingerprint(source, cancelled) != reviewed.source_digest:
            raise DiveError('The source scene changed after approval was prepared.')
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root, prefix='.opendive-assembly-') as temp:
            stage = Path(temp)
            (stage / 'plan.json').write_text(plan, encoding='utf-8')
            args = [str(source)] if source else []
            run_blender(blender, SCRIPT, stage, args, cancelled=cancelled, deadline=started + 240,
                        phase='build the assembly')
            if source and fingerprint(source, cancelled) != reviewed.source_digest:
                raise DiveError('The Blender source changed during the build.')
            if not all((stage / name).is_file() for name in ('scene.blend', 'asset.glb')):
                raise DiveError('Blender did not save the planned deliverables.')
            with Image.open(stage / 'hero.png') as first, Image.open(stage / 'detail.png') as second:
                hero, detail = first.convert('RGB'), second.convert('RGB')
                if hero.size != (768, 512) or hero.size != detail.size or not ImageChops.difference(hero, detail).getbbox():
                    raise DiveError('Blender did not render two distinct views.')
                sheet = Image.new('RGB', (1536, 512))
                sheet.paste(hero, (0, 0))
                sheet.paste(detail, (768, 0))
                sheet.save(stage / 'contact.png')
            if cancelled():
                raise DiveError('Assembly cancelled before publication.')
            output = root / f'Assembly-{stage.name.rsplit("-", 1)[-1]}'
            stage.rename(output)
        return WorkflowResult(output, f'Editable Blender scene, GLB and views saved in {output}')
    except (OSError, ValueError) as error:
        raise DiveError(f'Blender assembly could not be published. {error}') from error
