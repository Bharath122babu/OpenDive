import os,sys,time,tkinter as tk
from unittest.mock import patch
from PIL import Image
from opendive.core import Frame
from opendive.ui import App
from opendive.providers import Config
if sys.platform != 'win32':
    assert os.environ.get('OPENDIVE_TEST_DISPLAY')==os.environ.get('DISPLAY') and os.environ.get('DISPLAY')
class Backend:
    def __init__(self): self.opened=[]; self.captures=0
    def target(self): return 'test'
    def capture(self,**kw): self.captures+=1; return Frame.make(Image.new('RGB',(320,240),'white'))
    def open_app(self,a): self.opened.append(a)
class Provider:
    def __init__(self):
        from opendive.providers import Usage
        self.cfg=Config('openai','http://127.0.0.1:1','test'); self.usage=Usage(); self.frames=[]
    def ask(self,system,text,frame):
        self.usage.calls+=1; self.frames.append(frame); return '{"message":"ok","action":null}'
    def estimated_known_usd(self): return None
    def close(self): pass
root=tk.Tk(); d=Backend(); p=Provider(); app=App(root,d,p)
def until(f):
    end=time.monotonic()+5
    while not f() and time.monotonic()<end: root.update(); time.sleep(.01)
    assert f(),app.status.get()
with patch('opendive.ui.messagebox.askyesno',return_value=True):
    app.text.insert('1.0','open calculator'); app.prepare(); until(lambda:app.proposal is not None)
    assert d.captures==0 and p.usage.calls==0 and not d.opened
    app.approve(); until(lambda:not app.active()); assert d.opened==['calculator']
    app.text.delete('1.0','end'); app.text.insert('1.0','Explain screen'); app.api.set(True); app.screen.set(True)
    app.prepare(); until(lambda:app.staged is not None); assert p.usage.calls==0
    app.stop(); assert app.staged is None and p.usage.calls==0
    app.prepare(); until(lambda:app.staged is not None)
    reviewed = app.staged[1]
    with patch('opendive.ui.messagebox.askyesno',return_value=False):
        app.send_screen()
    assert p.usage.calls==0 and app.staged[1] is reviewed
    def stop_during_confirmation(*_, **options):
        assert options['parent'] is root
        app.stop()
        return True
    with patch('opendive.ui.messagebox.askyesno',side_effect=stop_during_confirmation):
        app.send_screen()
    assert p.usage.calls==0 and app.staged is None and not app.active()
    app.prepare(); until(lambda:app.staged is not None)
    reviewed = app.staged[1]
    app.send_screen(); until(lambda:not app.active()); assert p.usage.calls==1 and p.frames==[reviewed]
app.close(); print('PASS: actual Tk UI, local open route mocked, reviewed-screen send and discard, no implicit API call')
