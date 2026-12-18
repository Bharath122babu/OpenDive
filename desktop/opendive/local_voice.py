"""Opt-in offline speech for the floating bar. Models are loaded only on first use."""
from pathlib import Path
import re
import threading

from .core import DiveError


def interruptible(goal,plan):
    """A spoken correction can veto a plan, never approve or execute it."""
    done=threading.Event()
    def cancel():
        return goal.cancelled() or (done.is_set() and not goal.interrupted)
    def heard():
        if not done.is_set() and not goal.cancelled():
            goal.interrupted=True
            goal.engine.cancel()
    def watch():
        while not cancel():
            try:
                goal.correction=goal.listen(cancel,heard)
                return
            except DiveError as error:
                if goal.interrupted or cancel(): return
                if str(error).startswith('No clear speech'): continue
                goal.mic_error=str(error)
                heard()
                return
    monitor=threading.Thread(target=watch,daemon=True)
    monitor.start()
    try:
        return plan()
    finally:
        done.set()
        monitor.join()
        if goal.interrupted:
            raise DiveError(goal.mic_error or 'Planning interrupted. Review the correction before continuing.')


class LocalVoice:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.asr = self.tts = None
        self.lock = threading.Lock()
        self.mic = self.speaker = None
        self.language = 'en'
        self.style = 'af_heart'

    def capture(self, blocks, cancelled, on_voice=None):
        """End one 16 kHz turn after 640 ms of silence or a hard 15 s cap."""
        import numpy as np
        from faster_whisper.vad import get_vad_model

        session = get_vad_model().session
        h = np.zeros((1, 1, 128), np.float32)
        c = np.zeros_like(h)
        context = np.zeros(64, np.float32)
        frames = []
        voiced = quiet = 0
        for block in blocks:
            if cancelled():
                raise DiveError('Cancelled')
            samples = block.reshape(512)
            score, h, c = session.run(None, {
                'input': np.concatenate((context, samples))[None, :], 'h': h, 'c': c})
            context = samples[-64:]
            frames.append(samples)
            if score.item() >= .5:
                voiced += 1
                if voiced == 4 and on_voice: on_voice()
                quiet = 0
            else:
                quiet += 1
            if voiced >= 4 and quiet >= 20:
                break
            if len(frames) >= 468 or (len(frames) >= 218 and not voiced):
                break
        if voiced < 4:
            raise DiveError('No clear speech detected. Tap Talk to try again.')
        return np.concatenate(frames)

    def recognize(self, audio):
        if self.asr is None:
            from faster_whisper import WhisperModel
            self.asr = WhisperModel(str(self.directory / 'whisper-small'), device='cpu',
                                    compute_type='int8', cpu_threads=4, local_files_only=True)
        segments, _ = self.asr.transcribe(audio, language=self.language, beam_size=1,
                                          condition_on_previous_text=False)
        text = ' '.join(s.text.strip() for s in segments).strip()
        if not text or len(text) > 2000:
            raise DiveError('Please repeat the request.')
        # Dictation punctuation should not turn a local command into a model request.
        if re.fullmatch(r'(open|press|scroll) .+[.!?]', text, re.I):
            text = text[:-1]
        return text

    def listen(self, cancelled, on_voice=None):
        try:
            import sounddevice as sd
            from faster_whisper.vad import get_vad_model
            get_vad_model()
            if cancelled():
                raise DiveError('Cancelled')
            with sd.InputStream(device=self.mic, samplerate=16000, channels=1, dtype='float32', blocksize=512) as mic:
                def blocks():
                    while not cancelled():
                        block, overflow = mic.read(512)
                        if overflow:
                            raise DiveError('Microphone overflow. Please retry.')
                        yield block
                audio = self.capture(blocks(), cancelled, on_voice)
            if cancelled():
                raise DiveError('Cancelled')
            return self.recognize(audio)
        except DiveError:
            raise
        except Exception as exc:
            raise DiveError('Check your microphone, local voice dependencies and whisper-small files.') from exc

    def synthesize(self, text):
        with self.lock:
            if self.tts is None:
                from kokoro_onnx import Kokoro
                self.tts = Kokoro(str(self.directory / 'kokoro-v1.0.onnx'),
                                  str(self.directory / 'voices-v1.0.bin'))
            return self.tts.create(text, voice=self.style, lang='en-us')

    def speak(self, text, cancelled):
        try:
            import sounddevice as sd
            for sentence in re.split(r'(?<=[.!?])\s+|\n+', text[:1200]):
                if cancelled():
                    return
                if not sentence.strip():
                    continue
                samples, rate = self.synthesize(sentence)
                if cancelled():
                    return
                with sd.OutputStream(device=self.speaker, samplerate=rate, channels=1, dtype='float32') as out:
                    for i in range(0, len(samples), 1024):
                        if cancelled():
                            out.abort()
                            return
                        out.write(samples[i:i+1024])
        except Exception as exc:
            raise DiveError('Check your audio output and local Kokoro files.') from exc
