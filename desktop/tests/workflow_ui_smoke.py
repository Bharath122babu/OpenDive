"""Exercise the real Windows approval panel, Notepad and Blender workflows."""

import json
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
from unittest.mock import patch

from opendive.blender_job import find_blender
from opendive.native import Desktop
from opendive.ui import App
from tools.benchmark_workflows import make_fixture


def main():
    if sys.platform != 'win32':
        raise SystemExit('This smoke test requires an interactive Windows desktop.')
    with tempfile.TemporaryDirectory(prefix='opendive-workflow-ui-') as directory:
        work = Path(directory)
        source = work / 'desktop fixture.blend'
        blender = find_blender()
        make_fixture(blender, source)
        notes, projects = work / 'notes', work / 'projects'
        desktop = Desktop(blender=blender, notes_output=notes, blender_output=projects)
        root = tk.Tk()
        app = App(root, desktop)

        def until(condition, timeout=20):
            deadline = time.monotonic() + timeout
            while not condition() and time.monotonic() < deadline:
                root.update()
                time.sleep(0.01)
            root.update()
            assert condition(), app.status.get()

        def prepare(command):
            app.text.delete('1.0', 'end')
            app.text.insert('1.0', command)
            app.prepare()
            until(lambda: app.proposal is not None)
            assert app.approve_btn['text'] == 'Approve workflow'

        def approve(decision=True):
            with patch('opendive.ui.messagebox.askyesno', return_value=decision):
                app.approve()

        try:
            text = 'Café ✓ 🚀'
            prepare(f'Open Notepad, type {text}, and save as approval.txt')
            assert not notes.exists()
            approve(False)
            assert not notes.exists()
            approve()
            until(lambda: not app.active())
            assert app.workflow_result and app.output_button.winfo_ismapped(), app.status.get()
            assert (notes / 'approval.txt').read_text(encoding='utf-8-sig') == text

            prepare('Open Notepad, type wrong, and save as collision.txt')
            collision = notes / 'collision.txt'
            collision.write_text('original', encoding='utf-8')
            approve()
            until(lambda: not app.active())
            assert collision.read_text(encoding='utf-8') == 'original'
            assert 'already in use' in app.status.get(), app.status.get()

            def mesh_command(object_name):
                return f'Open Blender project "{source}", rename object "{object_name}" to "New Mesh", and export GLB'

            prepare(mesh_command('Missing object'))
            approve()
            until(lambda: not app.active())
            assert 'visible, editable mesh' in app.status.get(), app.status.get()
            assert not list(projects.iterdir())

            prepare(mesh_command('Original Housing'))
            approve()
            until(lambda: any(projects.iterdir()))
            app.stop_from_keyboard()
            until(lambda: not app.active())
            assert not list(projects.iterdir())
            assert 'stopped' in app.status.get().lower(), app.status.get()

            prepare(mesh_command('Mounting Collar'))
            approve()
            until(lambda: not app.active())
            assert app.workflow_result and app.output_button.winfo_ismapped(), app.status.get()
            assert (app.workflow_result.path / 'mesh.glb').is_file()
            plan = Path(__file__).resolve().with_name('cryogate.json')
            app.prepare_text(f'Build Blender scene from plan "{plan}"')
            until(lambda: app.proposal is not None)
            assert len(tuple(projects.iterdir())) == 1, 'Loading the plan published output before approval'
            approve()
            until(lambda: not app.active())
            assert app.workflow_result and app.preview.image is not None, app.status.get()
            assert (app.workflow_result.path / 'scene.blend').is_file()
            print(json.dumps({'decline_prevented_writes': True, 'unicode_note_verified': True,
                              'file_collision_preserved': True, 'missing_mesh_rejected': True,
                              'stop_discarded_partial_output': True, 'mesh_export_delivered': True,
                              'included_scene_rendered_in_workspace': True}))
        finally:
            app.close()
            until(lambda: app.closed)


if __name__ == '__main__':
    main()
