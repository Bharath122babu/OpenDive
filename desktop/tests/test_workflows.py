import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from opendive.blender_job import rename_mesh_and_export
from opendive.core import DiveError, Engine, local, parse_response
from opendive.workflows import MeshExport, Note, WorkflowResult, interpret, review


class Workflows(unittest.TestCase):
    def test_canonical_note_stays_local_and_requires_approval(self):
        with tempfile.TemporaryDirectory() as directory, patch('opendive.workflows.sys.platform', 'win32'):
            path = Path(directory).resolve() / 'brief.txt'
            command = 'Open Notepad, type Café ✓ 🚀, and save it as "brief.txt"'
            provider, backend = Mock(), Mock()
            engine = Engine(backend, provider)
            backend.review_workflow.side_effect = lambda spec, cancelled: review(
                spec, notes_output=directory, blender_output=None, cancelled=cancelled)
            backend.run_workflow.return_value = WorkflowResult(path, 'verified')
            proposal = engine.plan(command, cloud=True, workflow_cloud=True)
            self.assertEqual(proposal.workflow.spec, Note('Café ✓ 🚀', 'brief.txt'))
            self.assertEqual(proposal.workflow.path, path)
            provider.ask.assert_not_called()
            backend.run_workflow.assert_not_called()
            self.assertEqual(engine.approve(proposal).path, path)
            with self.assertRaises(DiveError):
                engine.approve(proposal)
            backend.run_workflow.assert_called_once()

    def test_note_rejects_existing_and_unsafe_names(self):
        with tempfile.TemporaryDirectory() as directory, patch('opendive.workflows.sys.platform', 'win32'):
            target = Path(directory) / 'present.txt'
            target.write_text('keep me')
            for name in ('present.txt', '../out.txt', 'NUL.txt', 'document.cmd', 'name.txt:alternate'):
                with self.subTest(name=name), self.assertRaises(DiveError):
                    review(Note('sample', name), notes_output=directory, blender_output=None,
                           cancelled=lambda: False)
            self.assertEqual(target.read_text(), 'keep me')

    def test_foreign_workflow_values_are_rejected_before_local_review(self):
        provider, backend = Mock(), Mock()
        engine = Engine(backend, provider)
        prompt = 'Please write Café into a new note called brief.txt with Notepad.'
        for reply in ('{"kind":"note","text":"wrong","filename":"brief.txt"}',
                      '{"kind":"note","kind":"mesh","text":"Café","filename":"brief.txt"}',
                      '{"kind":"unsupported"}'):
            provider.ask.return_value = reply
            with self.assertRaises(DiveError):
                engine.plan(prompt, cloud=True, workflow_cloud=True)
        backend.review_workflow.assert_not_called()

    def test_model_workflow_uses_text_and_still_requires_approval(self):
        provider, backend = Mock(), Mock()
        engine = Engine(backend, provider)
        provider.ask.return_value = json.dumps({'kind': 'note', 'text': 'Café', 'filename': 'brief.txt'})
        prompt = 'Please write Café into a new note called brief.txt with Notepad.'
        with self.assertRaises(DiveError):
            engine.plan(prompt, workflow_cloud=True)
        provider.ask.assert_not_called()
        proposal = engine.plan(prompt, cloud=True, workflow_cloud=True)
        self.assertEqual(proposal.action.workflow, Note('Café', 'brief.txt'))
        self.assertEqual(provider.ask.call_args.args[1:], (prompt,))
        backend.run_workflow.assert_not_called()
        engine.cancel()
        with self.assertRaises(DiveError):
            engine.approve(proposal)

    def test_workflow_uses_literal_windows_path_after_provider_normalization(self):
        provider = Mock()
        provider.ask.return_value = json.dumps({
            'kind': 'mesh', 'source': 'c:/projects/model.blend', 'object_name': 'Old', 'new_name': 'New',
        })
        with patch('opendive.workflows.sys.platform', 'win32'):
            prompt = r'In "C:\Projects\Model.blend", rename "Old" to "New" and export the mesh.'
            self.assertEqual(interpret(provider, prompt), MeshExport(r'C:\Projects\Model.blend', 'Old', 'New'))
            with self.assertRaises(DiveError):
                interpret(provider, prompt.replace('Model.blend', 'Other.blend'))

    def test_stale_source_rejected_before_launch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source.blend'
            source.write_bytes(b'original')
            reviewed = review(MeshExport(str(source), 'Before', 'After'), notes_output=None,
                              blender_output=root / 'output', cancelled=lambda: False)
            source.write_bytes(b'changed')
            with patch('opendive.blender_job.find_blender', return_value=Path('blender')), \
                 patch('opendive.blender_job.run_blender') as launch, \
                 self.assertRaisesRegex(DiveError, 'changed after review'):
                rename_mesh_and_export(reviewed)
            launch.assert_not_called()
            self.assertFalse((root / 'output').exists())

    def test_unicode_is_valid_and_generic_provider_cannot_create_workflow(self):
        self.assertEqual(local('type Café ✓ 🚀').text, 'Café ✓ 🚀')
        with self.assertRaises(DiveError):
            parse_response('{"message":"x","action":{"kind":"workflow","workflow":{}}}')
