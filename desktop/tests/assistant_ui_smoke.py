"""Test conversation, interruption, memory, device setup and a visible target on Windows."""
import json
import time
import threading
import tkinter as tk
from unittest.mock import patch
from PIL import Image
from opendive import settings
from opendive.ui import App
from opendive.core import Frame, Action
from opendive.guide import highlight
from opendive.local_voice import LocalVoice
from opendive.providers import Config, Usage


class Model:
    cfg=Config('openai','http://127.0.0.1:18765/v1/chat/completions','smoke')
    usage=Usage()
    def __init__(self): self.prompts=[]
    def estimated_known_usd(self): return None
    def close(self): pass
    def ask(self,system,text,frame):
        self.prompts.append(text)
        return json.dumps(dict(message='A green apple',action=None))


class Voice(LocalVoice):
    def __init__(self):
        super().__init__('.')
        self.turns=iter(['Name a fruit','What color is it?','stop'])
        self.interrupts=0
        self.playing=threading.Event()

    def speak(self,text,cancelled):
        self.playing.set()
        deadline=time.monotonic()+3
        while not cancelled() and time.monotonic()<deadline:
            time.sleep(.01)
        if cancelled(): self.interrupts+=1
        self.playing.clear()

    def listen(self,cancelled,on_voice=None):
        if on_voice:
            assert self.playing.wait(1)
            on_voice()
            time.sleep(.05)
        return next(self.turns)


def main():
    root=tk.Tk()
    model=Model()
    voice=Voice()
    app=App(root,object(),model,voice_engine=voice)
    try:
        root.update()
        app.api.set(True)
        app.history.set(True)
        app.read_aloud.set(True)
        app.continuous.set(True)
        with patch('opendive.ui.messagebox.askyesno',return_value=True) as consent:
            app.voice()
            deadline=time.monotonic()+7
            while time.monotonic()<deadline and (app.active() or app.conversing):
                root.update()
                time.sleep(.01)
            assert consent.call_count==1
        assert voice.interrupts==2 and len(model.prompts)==2,(voice.interrupts,model.prompts,app.status.get())
        assert 'A green apple' in model.prompts[1]
        assert not app.conversing and not app.active()
        app.forget()
        assert not app.dialogue.pairs
        app.expand()
        app.toggle_model_options()
        settings.setup(app)
        root.update()
        modal=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
        assert modal.winfo_ismapped()
        modal.event_generate('<Escape>')
        root.update()
        if modal.winfo_exists(): modal.destroy()
        frame=Frame.make(Image.new('RGB',(400,300)),origin=(200,100),display_size=(1280,720))
        marker=highlight(root,frame,Action('point',x=500,y=500))
        root.update()
        assert marker.winfo_ismapped()
        assert (marker.winfo_x(),marker.winfo_y())==(358,208)
        marker.destroy()
        print('PASS: 2 interrupted replies, voice Stop, memory, Forget, setup and target marker')
    finally:
        app.close()


if __name__=='__main__': main()
