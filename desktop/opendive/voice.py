"""Explicit local Whisper transcription. No background recording or cloud audio."""
import io, wave, ipaddress, threading, time
from urllib.parse import urlsplit
import requests
from .core import DiveError

MAX_AUDIO=480_000*2+44 # 30s, 16kHz, mono, signed 16 bit

def transcribe(wav, endpoint='http://127.0.0.1:8080/inference'):
    u=urlsplit(endpoint)
    try: local=ipaddress.ip_address(u.hostname).is_loopback
    except ValueError: local=False
    if not local or u.scheme!='http' or u.username or u.password or u.query or u.fragment: raise DiveError('Whisper endpoint must use literal HTTP loopback')
    if not 44<=len(wav)<=MAX_AUDIO: raise DiveError('Invalid audio size')
    try:
        with wave.open(io.BytesIO(wav),'rb') as f:
            if (f.getframerate(),f.getnchannels(),f.getsampwidth())!=(16000,1,2) or not 1<=f.getnframes()<=480000 or len(f.readframes(f.getnframes()))!=f.getnframes()*2: raise DiveError('Expected 16kHz mono 16-bit WAV, up to 30 seconds')
    except (wave.Error,EOFError): raise DiveError('Invalid WAV') from None
    try:
        with requests.Session() as s:
            s.trust_env=False
            with s.post(endpoint,files={'file':('voice.wav',wav,'audio/wav')},data={'response_format':'json'},timeout=(3,20),allow_redirects=False,stream=True) as r:
                if r.status_code!=200: raise DiveError('Whisper service returned an error')
                buf=bytearray(); start=time.monotonic()
                for part in r.iter_content(4096):
                    if len(buf)+len(part)>32768 or time.monotonic()-start>20: raise DiveError('Whisper response limit exceeded')
                    buf.extend(part)
                import json
                text=json.loads(buf)['text']
                if not isinstance(text,str) or len(text)>2000: raise DiveError('Invalid transcription')
                return text.strip()
    except (requests.RequestException,ValueError,KeyError,TypeError): raise DiveError('Local Whisper unavailable or incompatible') from None

def record(seconds=5, *, cancelled=lambda:False):
    if type(seconds) is not int or not 1<=seconds<=30: raise DiveError('Record 1–30 seconds')
    try:
        import sounddevice as sd
        data=bytearray()
        if cancelled(): raise DiveError('Cancelled')
        with sd.RawInputStream(samplerate=16000,channels=1,dtype='int16',blocksize=1600) as stream:
            for _ in range(seconds*10):
                if cancelled(): raise DiveError('Cancelled')
                chunk,overflow=stream.read(1600)
                if overflow: raise DiveError('Audio input overflow; try again')
                data.extend(chunk)
        if cancelled(): raise DiveError('Cancelled')
        buf=io.BytesIO()
        with wave.open(buf,'wb') as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(16000); f.writeframes(data)
        return buf.getvalue()
    except DiveError: raise
    except Exception: raise DiveError('Microphone unavailable; install optional audio dependencies and grant permission') from None
