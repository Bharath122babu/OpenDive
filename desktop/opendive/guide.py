"""Show a transient, click-through target marker without injecting input."""
import sys
import tkinter as tk
from .session import position


def highlight(root, frame, action):
    x,y=position(frame,action)
    key='#020103'
    win=tk.Toplevel(root)
    win.withdraw()
    win.overrideredirect(True)
    win.attributes('-topmost',True)
    width,height=frame.display_size or (root.winfo_screenwidth(),root.winfo_screenheight())
    left=max(0,min(x-42,width-84))
    top=max(0,min(y-42,height-84))
    win.geometry(f'84x84+{left}+{top}')
    if sys.platform=='win32':
        win.attributes('-transparentcolor',key)
    canvas=tk.Canvas(win,width=84,height=84,bg=key,highlightthickness=0)
    canvas.pack()
    cx,cy=x-left,y-top
    for radius,color,stroke in ((26,'#0f1425',8),(26,'#66edce',4),(4,'#91a6ff',3)):
        canvas.create_oval(cx-radius,cy-radius,cx+radius,cy+radius,outline=color,width=stroke)
    win.update_idletasks()
    if sys.platform=='win32':
        import ctypes
        from ctypes import wintypes
        user=ctypes.WinDLL('user32')
        user.GetParent.argtypes=[wintypes.HWND]
        user.GetParent.restype=wintypes.HWND
        hwnd=wintypes.HWND(user.GetParent(win.winfo_id()))
        # Transparent to hit testing, excluded from Alt-Tab, cannot activate.
        style=user.GetWindowLongW(hwnd,-20)
        user.SetWindowLongW(hwnd,-20,style|0x80000|0x20|0x80|0x08000000)
    win.deiconify()
    win.after(2500,win.destroy)
    return win
