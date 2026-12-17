"""Exercise the Tk approval, delivery, and cancellation flow with real Blender."""

import argparse
import json
from pathlib import Path
import tempfile
import time
import tkinter as tk
from unittest.mock import patch

from opendive.blender_job import find_blender
from opendive.native import Desktop
from opendive.ui import App
from opendive.orrery import Orrery


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--blender', type=Path)
    args = parser.parse_args()
    blender = find_blender(args.blender)
    with tempfile.TemporaryDirectory(prefix='opendive-blender-ui-') as directory:
        output = Path(directory)
        root = tk.Tk()
        app = App(root, Desktop(blender=blender, blender_output=output))

        def until(condition, timeout):
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline and not condition():
                root.update()
                time.sleep(.015)
            root.update()
            assert condition(), app.status.get()

        try:
            app.prepare_text(Orrery().command())
            until(lambda: app.proposal is not None, 5)
            assert not tuple(output.iterdir()), 'Blender wrote before approval'
            with patch('opendive.ui.messagebox.askyesno', return_value=False):
                app.approve()
            assert not tuple(output.iterdir()), 'Blender wrote after approval was declined'
            with patch('opendive.ui.messagebox.askyesno', return_value=True):
                app.approve()
            until(lambda: not app.active(), 90)
            assert app.blender_result and app.blender_result.project.is_file(), app.status.get()
            assert app.preview.image is not None and app.project_button.winfo_ismapped()
            completed = app.blender_result.folder

            app.prepare_text(Orrery().command())
            until(lambda: app.proposal is not None, 5)
            with patch('opendive.ui.messagebox.askyesno', return_value=True):
                app.approve()
            until(lambda: any(item.name.startswith('.opendive-orrery-') for item in output.iterdir()), 5)
            stop_started = time.perf_counter()
            app.stop()
            until(lambda: not app.active(), 10)
            assert list(output.iterdir()) == [completed], 'Cancelled job published or left a partial project'
            print(json.dumps({'approval_required': True, 'preview_shown': True, 'open_project_button': True,
                              'cancellation_discarded_partial_output': True,
                              'cancel_return_seconds': round(time.perf_counter() - stop_started, 3)}))
        finally:
            app.close()
            while not app.closed:
                root.update()
                time.sleep(.03)


if __name__ == '__main__':
    main()
