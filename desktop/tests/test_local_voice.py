from unittest import TestCase
from unittest.mock import Mock
from opendive.local_voice import LocalVoice
from opendive.core import DiveError


class LocalVoiceTests(TestCase):
    def setUp(self):
        self.voice = LocalVoice('.')
        self.voice.asr = Mock()

    def hear(self, text):
        self.voice.asr.transcribe.return_value = ([Mock(text=text)], None)
        return self.voice.recognize(None)

    def test_punctuation(self):
        self.assertEqual(self.hear('Open calculator.'), 'Open calculator')
        self.assertEqual(self.hear('Scroll down.'), 'Scroll down')
        self.assertEqual(self.hear('Type hello!'), 'Type hello!')
        self.assertEqual(self.hear('Where is the file?'), 'Where is the file?')

    def test_empty(self):
        with self.assertRaises(DiveError):
            self.hear('   ')

    def test_oversize(self):
        with self.assertRaises(DiveError):
            self.hear('x' * 2001)
