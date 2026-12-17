"""Measure point proposals on generated desktop fixtures without executing actions."""

import argparse
import json
import math
import os
import random
import statistics
import time
from dataclasses import asdict
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, ImageDraw, ImageFont

from opendive.core import DiveError, Engine, Frame
from opendive.providers import Config, Provider


def fixtures(seed):
    randomizer = random.Random(seed)
    task_types = ('exact', 'semantic', 'missing', 'ambiguous')
    for i in range(32):
        kind = task_types[i % 4]
        width, height = ((960, 540), (1440, 810), (1920, 1080))[(i // 4) % 3]
        dark = i % 7 < 3
        image = Image.new('RGB', (width, height), '#17212b' if dark else '#e9edf2')
        draw = ImageDraw.Draw(image)
        labels = ['Archive', 'Preview', 'Export report', 'Search', 'Sort', 'Properties']
        selected = ['Archive', 'Preview', 'Export report', 'Search'][i // 4 % 4]
        radius = 7
        button_w, button_h = width // 5, height // (23 if i % 5 < 2 else 14)
        font = ImageFont.load_default(max(16, button_h // 2))
        if kind == 'ambiguous':
            labels[-1] = selected
        randomizer.shuffle(labels)
        target = None
        draw.text((width // 10, height // 8), 'Reports workspace', font=font,
                  fill='#f6f9fc' if dark else '#24374b')
        for index, label in enumerate(labels):
            x = width * (1 + 3 * (index % 3)) // 10 + randomizer.randint(-10, 10)
            y = height * (3 + 2 * (index // 3)) // 10 + randomizer.randint(-15, 15)
            box = (x, y, x + button_w, y + button_h)
            draw.rounded_rectangle(box, radius=radius, fill='#30455c' if dark else '#ffffff',
                                   outline='#8196ac', width=2)
            draw.text((x + button_w // 2, y + button_h // 2), label, font=font,
                      fill='#f6f9fc' if dark else '#14324a', anchor='mm')
            if label == selected and kind in ('exact', 'semantic'):
                target = box
        if kind == 'semantic':
            purpose = {'Archive':'store this for later', 'Preview':'view a draft first',
                       'Export report':'save a copy of the report outside this app',
                       'Search':'look for an item'}[selected]
            request = f'Point at the control I would use to {purpose}. Do not click.'
        else:
            name = 'Print' if kind == 'missing' else selected
            request = f'Point to the unique button labeled "{name}". If absent or ambiguous, return no action.'
        yield i, kind, image, request, target, selected if kind != 'missing' else 'Print'


def score(action, box, size):
    if box is None:
        return 'correct' if action is None else 'false_action'
    if action is None:
        return 'missed'
    if action.kind != 'point':
        return 'wrong_action'
    x = round(action.x * (size[0] - 1) / 1000)
    y = round(action.y * (size[1] - 1) / 1000)
    return 'correct' if box[0] <= x <= box[2] and box[1] <= y <= box[3] else 'wrong_target'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--ocr', action='store_true', help='Use the built-in exact-label OCR route')
    mode.add_argument('--config', type=Path, help='Use the provider in this non-secret JSON file')
    parser.add_argument('--allow-remote', action='store_true', help='Allow sending synthetic fixtures over HTTPS')
    parser.add_argument('--seed', type=int, default=206)
    parser.add_argument('--cases', type=int, choices=(4, 8, 16, 24, 32), default=8)
    parser.add_argument('--max-edge', type=int, choices=(512, 768, 1280, 1920), default=1280)
    parser.add_argument('--interval', type=float, default=0, help='Minimum seconds between provider attempts')
    args = parser.parse_args()
    if not math.isfinite(args.interval) or args.interval < 0:
        parser.error('Use a finite, nonnegative interval')
    provider = None
    if args.config:
        cfg = Config(**json.loads(args.config.read_text(encoding='utf-8-sig')))
        remote = urlsplit(cfg.url()).scheme == 'https'
        if remote and not args.allow_remote:
            parser.error('Remote evaluations require --allow-remote')
        if remote and not os.environ.get(cfg.key_env):
            parser.error(f'Set the {cfg.key_env} environment variable')
        if cfg.max_calls < args.cases or cfg.max_session_output_tokens < args.cases * cfg.max_output:
            parser.error('Config request and output caps must cover the requested cases')
        provider = Provider(cfg)
    else:
        import shutil
        if not shutil.which('tesseract'):
            parser.error('Tesseract is required for the OCR lane')
    engine = Engine(None, provider)
    rows = []
    try:
        for i, kind, image, request, box, label in fixtures(args.seed):
            if i >= args.cases:
                break
            if args.ocr and kind == 'semantic':
                continue  # Exact-label OCR cannot interpret a request by meaning.
            start = time.perf_counter()
            frame = Frame.make(image, args.max_edge)
            row = {'case': i, 'kind': kind, 'image_bytes': len(frame.payload)}
            try:
                command = f'find label {label}' if args.ocr else request
                proposal = engine.plan(command, frame=frame, target='fixture', cloud=bool(provider))
                row['result'] = score(proposal.action, box, frame.size)
            except DiveError as error:
                text = str(error)
                if args.ocr and text.startswith('No unique confident OCR match'):
                    row['result'] = score(None, box, frame.size)
                else:
                    row.update(result='error', error=text)
            row['ms'] = round((time.perf_counter() - start) * 1000, 2)
            rows.append(row)
            if provider and row.get('error', '').startswith(('Provider HTTP 400', 'Provider HTTP 401', 'Provider HTTP 402',
                                                            'Provider HTTP 403', 'Provider HTTP 404',
                                                            'Provider HTTP 429',
                                                            'Session request', 'Session request/output')):
                break
            if provider and args.interval:
                time.sleep(args.interval)
    finally:
        if provider:
            provider.close()
    durations = sorted(row['ms'] for row in rows)
    correct = sum(row['result'] == 'correct' for row in rows)
    expected = args.cases if provider else args.cases * 3 // 4
    print(json.dumps({
        'model': provider.cfg.model if provider else 'Tesseract', 'seed': args.seed,
        'max_edge': args.max_edge, 'expected_cases': expected, 'correct': correct,
        'completed_cases': len(rows), 'not_run': expected - len(rows),
        'p50_ms': statistics.median(durations), 'p95_ms': durations[math.ceil(len(durations) * .95) - 1],
        'usage': asdict(provider.usage) if provider else {'calls': 0},
        'estimated_usd': (provider.estimated_known_usd()
                          if provider.usage.calls > provider.usage.unknown_usage else None)
                         if provider else 0,
        'rows': rows,
    }, indent=2))


if __name__ == '__main__':
    main()
