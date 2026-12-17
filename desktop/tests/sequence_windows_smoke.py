"""Opt-in Windows test. Moves the pointer only across a disposable window."""
import sys
import time
import tkinter as tk

from opendive.core import Engine
from opendive.native import Desktop
from opendive.session import execute_steps
from opendive.guide import highlight


def main():
    if sys.platform!='win32' or '--interactive' not in sys.argv: raise SystemExit('Use --interactive on Windows')
    desktop=Desktop()
    before=desktop.gui.position()
    root=tk.Tk()
    root.title('OpenDive · pointer verification')
    root.geometry('460x300+150+150')
    root.configure(bg='#1e2333')
    root.attributes('-topmost',True)
    root.update()
    root.focus_force()
    target='win:'+str(desktop.windows.user32.GetAncestor(root.winfo_id(),2))
    try:
        for _ in range(10):
            root.update()
            time.sleep(.05)
        assert desktop.target()==target
        frame=desktop.capture()
        engine=Engine(desktop)
        commands=['point 250 500','point 750 500']
        p=engine.plan(commands[0],frame=frame,target=target)
        marker=highlight(root,frame,p.action)
        root.update()
        assert desktop.target()==target,'Marker stole focus'
        x,y=marker.winfo_x()+42,marker.winfo_y()+42
        desktop.windows.require_foreground_at(x,y)
        marker.destroy()
        root.update()
        time.sleep(.2)
        result=execute_steps(engine,p,commands,True,lambda:False)
        assert result.completed==2 and result.verified,result
        print('PASS: non-activating overlay, click-through, two verified pointer moves')
    finally:
        root.destroy()
        desktop.gui.moveTo(*before)


if __name__=='__main__': main()
