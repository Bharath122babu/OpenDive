import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from opendive.core import DiveError, Engine
from opendive.scene_plan import review, validate
from opendive.workflows import SceneInput


def sample():
    return {
        'materials': {'Titanium': [0.6, 0.6, 0.6, 0.8, 0]},
        'parts': [['Fixture', 'box', 'Titanium', [0, 0, 1], [1, 1, 1], [0, 0, 0]]],
        'views': [[[7, -6, 4], [0, 0, 1], 4], [[-6, 4, 5], [0, 0, 1], 4]],
        'frame': 1,
    }


class ScenePlanTests(unittest.TestCase):
    def test_rejects_unknown_operations_and_undeclared_materials(self):
        part = sample()
        part['parts'][0][1] = 'python'
        with self.assertRaises(DiveError):
            validate(part)
        part['parts'][0][1:3] = ['box', 'Missing']
        with self.assertRaisesRegex(DiveError, 'undeclared material'):
            validate(part)

    def test_rejects_extra_fields_invalid_frames_and_nonfinite_values(self):
        for key, value in (('script', 'run me'), ('frame', False), ('frame', 97)):
            with self.subTest(key=key, value=value):
                plan = sample()
                plan[key] = value
                with self.assertRaises(DiveError):
                    validate(plan)
        plan = sample()
        plan['parts'][0][3][0] = float('nan')
        with self.assertRaises(DiveError):
            validate(plan)

    def test_scene_approval_uses_reviewed_values_after_file_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'my scene.json'
            path.write_text(json.dumps(sample()), encoding='utf-8')
            backend = Mock()
            backend.review_workflow.side_effect = lambda spec, cancelled: review(
                spec, blender_output=folder, cancelled=cancelled)
            engine = Engine(backend)
            proposal = engine.plan(f'Build Blender scene from plan "{path}"')
            backend.run_workflow.assert_not_called()
            path.write_text('{}', encoding='utf-8')
            engine.approve(proposal)
            reviewed = backend.run_workflow.call_args.args[0]
            self.assertEqual(json.loads(reviewed.spec.plan_json), sample())
            with self.assertRaises(DiveError):
                engine.approve(proposal)

    def test_reused_mesh_without_source_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'input.json'
            plan = sample()
            plan['parts'][0][1] = 'source:Bin-1234'
            path.write_text(json.dumps(plan), encoding='utf-8')
            with self.assertRaisesRegex(DiveError, 'requires an existing Blender source'):
                review(SceneInput(str(path), None), blender_output=folder, cancelled=lambda: False)
