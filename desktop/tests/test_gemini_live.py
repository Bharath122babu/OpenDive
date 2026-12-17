from collections import deque
import json
import unittest
from unittest.mock import patch

from opendive.core import DiveError
from opendive.gemini_live import GeminiLive
from opendive.orrery import Orrery


class Socket:
    def __init__(self, messages):
        self.messages = deque(messages)
        self.sent = []

    def send(self, data):
        self.sent.append(json.loads(data))

    def recv(self, *, timeout):
        return json.dumps(self.messages.popleft())


class Microphone:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def read(self, count):
        return bytes(count * 2), False


class Audio:
    def RawInputStream(self, **options):
        return Microphone()


def tool_message(**settings):
    return {'toolCall': {'functionCalls': [{'id': 'draft', 'name': 'prepare_orrery', 'args': settings}]}}


class GeminiLiveTests(unittest.TestCase):
    def turn(self, messages, frame=None, cancelled=lambda: False):
        socket = Socket([{'setupComplete': {}}, *messages, {'serverContent': {'turnComplete': True}}])
        with patch('opendive.gemini_live.TURN_SECONDS', 1):
            result = GeminiLive().exchange(socket, Audio(), window_frame=frame, cancelled=cancelled,
                                           on_phase=lambda _: None)
        return socket.sent, result

    def test_voice_drafts_instead_of_executes(self):
        sent, result = self.turn([tool_message(rings=3, palette='ice', tilt=35, seed=202)])
        self.assertEqual(result.orrery, Orrery(3, 'ice', 35, 202))
        self.assertEqual(sent[0]['setup']['model'], 'models/gemini-4-live')
        self.assertEqual(sent[1], {'realtimeInput': {'activityStart': {}}})
        self.assertIn({'realtimeInput': {'activityEnd': {}}}, sent)
        self.assertTrue(any('audio' in msg.get('realtimeInput', {}) for msg in sent))
        self.assertFalse(any('video' in msg.get('realtimeInput', {}) for msg in sent))
        self.assertEqual(sent[-1]['toolResponse']['functionResponses'][0]['response']['status'],
                         'awaiting_user_approval')

    def test_rejects_invalid_parameters_and_cancelled_drafts(self):
        sent, result = self.turn([tool_message(rings=99)])
        self.assertIsNone(result.orrery)
        self.assertEqual(sent[-1]['toolResponse']['functionResponses'][0]['response']['status'], 'rejected')
        _, result = self.turn([tool_message(), {'toolCallCancellation': {'ids': ['draft']}}])
        self.assertIsNone(result.orrery)

    def test_explicit_frame_stream_limit(self):
        sent, _ = self.turn([], frame=lambda: ('image/jpeg', b'image'))
        self.assertEqual(sum('video' in m.get('realtimeInput', {}) for m in sent), 1)
        with self.assertRaisesRegex(DiveError, 'session limit'):
            self.turn([], frame=lambda: ('image/jpeg', bytes(200_001)))

    def test_stop_prevents_setup_and_media(self):
        socket = Socket([])
        with self.assertRaisesRegex(DiveError, 'stopped'):
            GeminiLive().exchange(socket, Audio(), window_frame=None, cancelled=lambda: True,
                                  on_phase=lambda _: None)
        self.assertEqual(socket.sent, [])
