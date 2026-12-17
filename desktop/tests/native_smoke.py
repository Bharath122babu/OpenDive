"""Run only on a disposable X11 display created by tools/test-native.sh."""
import os, tkinter as tk, time
from opendive.native import Desktop
from opendive.core import Engine, DiveError
from opendive.ui import App
assert os.environ.get('OPENDIVE_TEST_DISPLAY')==os.environ.get('DISPLAY') and os.environ.get('DISPLAY'), 'Use isolated display runner'
root=tk.Tk(); root.geometry('400x300+20+20'); root.title('Test target'); count=[]
b=tk.Button(root,text='Click test',command=lambda:count.append(1)); b.place(x=80,y=80,width=100,height=50)
root.update(); root.focus_force(); root.update(); time.sleep(.15)
d=Desktop(); d.gui.moveTo(40,40); root.focus_force(); root.update(); time.sleep(.1)
e=Engine(d); target=d.target(); assert target
frame=d.capture(); x=round((b.winfo_rootx()+50)*1000/(frame.size[0]-1)); y=round((b.winfo_rooty()+25)*1000/(frame.size[1]-1))
p=e.plan(f'click {x} {y}',frame=frame,target=target); assert not count
e.approve(p); root.update(); assert count==[1],count
try: e.approve(p); raise AssertionError('repeat approved')
except DiveError: pass
root.update(); frame=d.capture(); p=e.plan(f'click {x} {y}',frame=frame,target=d.target()); b.configure(text='Changed'); root.update(); time.sleep(.1)
try: e.approve(p); raise AssertionError('stale screen approved')
except DiveError: pass
assert count==[1]; root.destroy()
root=tk.Tk(); app=App(root,d); root.update(); app.text.insert('1.0','scroll down'); app.prepare(); root.update(); app.stop(); root.update(); assert app.proposal is None; app.close()
print('PASS: native capture, focus, approved click on test widget, duplicate rejection, changed-screen rejection, UI startup and stop')
