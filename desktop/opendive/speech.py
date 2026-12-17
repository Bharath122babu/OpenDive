"""Windows offline dictation and playback. No shell interpolation of user data."""
import os
import subprocess
import time
from .core import DiveError

_HEADER = """
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Speech
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
[Console]::InputEncoding=[Text.UTF8Encoding]::new($false)
"""
_LISTEN = """
$r=[System.Speech.Recognition.SpeechRecognitionEngine]::new()
$words=[System.Speech.Recognition.Choices]::new([string[]]@(
    'open calculator','open notepad','open text editor','scroll up','scroll down','press tab','press enter'))
$builder=[System.Speech.Recognition.GrammarBuilder]::new($words)
$builder.Culture=$r.RecognizerInfo.Culture
$commands=[System.Speech.Recognition.Grammar]::new($builder)
$commands.Priority=2
$r.LoadGrammar($commands)
$r.LoadGrammar([System.Speech.Recognition.DictationGrammar]::new())
$r.SetInputToDefaultAudioDevice()
$result=$r.Recognize([TimeSpan]::FromSeconds(7))
if ($result -and $result.Confidence -ge 0.35) { [Console]::Write($result.Text) }
$r.Dispose()
"""
_SPEAK = """
$s=[System.Speech.Synthesis.SpeechSynthesizer]::new()
$s.Speak([Console]::In.ReadToEnd())
$s.Dispose()
"""

def run(script, text='', *, cancelled=lambda: False, timeout=22):
    if os.name != 'nt':
        raise DiveError('Windows speech unavailable. Configure local Whisper for dictation.')
    if cancelled():
        raise DiveError('Cancelled')
    exe = os.path.join(os.environ['SystemRoot'], 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')
    try:
        with subprocess.Popen([exe, '-NoProfile', '-NonInteractive', '-Command', _HEADER + script],
                              creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
            deadline = time.monotonic() + timeout
            data = text.encode('utf-8')
            try:
                while not cancelled() and time.monotonic() < deadline:
                    try:
                        output, _ = child.communicate(data, timeout=.08)
                        if child.returncode:
                            raise DiveError('Check Windows speech language, audio device and microphone permissions.')
                        return output.decode('utf-8-sig').strip()
                    except subprocess.TimeoutExpired:
                        data = None
                raise DiveError('Cancelled' if cancelled() else 'Speech timed out. Try a shorter phrase.')
            finally:
                if child.poll() is None:
                    child.kill()
                    child.communicate()
    except OSError:
        raise DiveError('Windows speech service unavailable.') from None

def listen(cancelled):
    text = run(_LISTEN, cancelled=cancelled)
    if not text:
        raise DiveError('No clear speech detected. Tap Talk to try again.')
    return text

def speak(text, cancelled):
    run(_SPEAK, text[:1200], cancelled=cancelled, timeout=150)
