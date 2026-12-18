"""Bounded Windows accessibility lookup for a user-specified visible label."""

import json
from pathlib import Path
import subprocess
import sys

from .core import Action, DiveError


def query(hwnd,label):
    try:
        result = subprocess.run(
            [sys.executable, '-m', 'opendive.accessibility'],
            input=json.dumps({'hwnd': hwnd, 'label': label}).encode('utf-8'),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=2.0, check=True, creationflags=subprocess.CREATE_NO_WINDOW,
            cwd=Path(__file__).resolve().parent.parent,
        )
        rectangles = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return rectangles


def locate(frame, hwnd, label):
    """Return one point, defer to OCR if unavailable, or reject ambiguity."""
    rectangles=query(hwnd,label)
    if rectangles is None:
        return None

    x, y = frame.origin
    width, height = frame.size
    visible = []
    for left, top, right, bottom in rectangles:
        box = max(left, x), max(top, y), min(right, x + width), min(bottom, y + height)
        if box[0] >= box[2] or box[1] >= box[3]:
            continue
        # Providers can expose both a named control and its child text at the same location.
        for index, existing in enumerate(visible):
            overlap = (max(box[0], existing[0]), max(box[1], existing[1]),
                       min(box[2], existing[2]), min(box[3], existing[3]))
            if overlap == box or overlap == existing:
                visible[index] = overlap
                break
        else:
            visible.append(box)

    if len(visible) > 1:
        raise DiveError('More than one visible control has that name; specify a different label')
    if not visible:
        return None
    left, top, right, bottom = visible[0]
    center_x, center_y = (left + right - 1) / 2, (top + bottom - 1) / 2
    return Action('point', round((center_x - x) * 1000 / max(1, width - 1)),
                  round((center_y - y) * 1000 / max(1, height - 1)))


def read_rectangles(hwnd, label):
    # An app can stall an accessibility request. This code runs in a child process.
    import uiautomation as automation

    root = automation.ControlFromHandle(hwnd)
    if root is None:
        return None
    wanted = ' '.join(label.casefold().split()) if label is not None else None
    seen = []
    for index, (control, _) in enumerate(automation.WalkControl(root, maxDepth=16)):
        if index >= 600:
            return seen if wanted is None else None
        if wanted is None:
            if control.ControlTypeName not in ('ButtonControl','MenuItemControl','TabItemControl',
                                               'CheckBoxControl','ComboBoxControl','HyperlinkControl','EditControl'):
                continue
            name=control.Name.strip()
            if name and not control.IsOffscreen:
                box=control.BoundingRectangle
                if box.right>box.left and box.bottom>box.top:
                    seen.append([name[:64],box.left,box.top,box.right,box.bottom])
            if len(seen)>=48: break
            continue
        if ' '.join(control.Name.casefold().split()) != wanted or control.IsOffscreen:
            continue
        box = control.BoundingRectangle
        seen.append([box.left, box.top, box.right, box.bottom])
    return seen


if __name__ == '__main__':
    request = json.loads(sys.stdin.buffer.read(4096))
    print(json.dumps(read_rectangles(request['hwnd'], request['label'])))
