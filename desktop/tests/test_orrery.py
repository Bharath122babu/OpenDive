import unittest

from opendive.core import DiveError, Engine, local, parse_response
from opendive.orrery import Orrery


class BlenderBackend:
    def __init__(self):
        self.jobs = []

    def create_orrery(self, spec, *, cancelled):
        if cancelled():
            raise DiveError('Cancelled')
        self.jobs.append(spec)
        return 'generated project'


class OrreryTests(unittest.TestCase):
    def test_local_parameters_and_approval(self):
        backend = BlenderBackend()
        engine = Engine(backend)
        planned = engine.plan('Build an orrery with 5 rings, ice palette, tilt 45 degrees, seed 771', cloud=True)
        self.assertIsNone(planned.frame)
        self.assertEqual(planned.action.orrery, Orrery(5, 'ice', 45, 771))
        self.assertEqual(backend.jobs, [])
        self.assertEqual(engine.approve(planned), 'generated project')
        with self.assertRaisesRegex(DiveError, 'No current proposal'):
            engine.approve(planned)
        self.assertEqual(backend.jobs, [Orrery(5, 'ice', 45, 771)])

    def test_rejects_outside_the_supported_parameters(self):
        for text in ('Create an orrery with 300 rings', 'Build an orrery with violet palette',
                     'Create a Blender orrery with seed 5, seed 13',
                     'Create an orrery with run arbitrary code'):
            with self.subTest(text=text), self.assertRaises(DiveError):
                local(text)

    def test_blender_action_cannot_come_from_a_model(self):
        with self.assertRaises(DiveError):
            parse_response('{"message":"run Blender","action":{"kind":"blender","orrery":{"rings":4}}}')

    def test_stopped_blender_proposal_does_not_start(self):
        backend = BlenderBackend()
        engine = Engine(backend)
        planned = engine.plan('create a Blender orrery')
        engine.cancel()
        with self.assertRaises(DiveError):
            engine.approve(planned)
        self.assertFalse(backend.jobs)
