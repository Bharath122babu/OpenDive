"""Native desktop bridge for the primary display and foreground input."""
import os, sys
from PIL import ImageGrab
from .core import Frame, DiveError, validate_action
from dataclasses import asdict

class Desktop:
    def __init__(self, max_edge=1280, profile="adaptive", *, blender=None, blender_output=None, notes_output=None):
        self.max_edge=max_edge; self.profile=profile
        self.blender = blender
        self.blender_output = blender_output
        self.notes_output = notes_output
        self.windows = None
        if sys.platform == 'win32':
            from .windows import WindowsDesktop
            self.windows = WindowsDesktop()
            self.windows.configure_dpi()
        if sys.platform.startswith('linux') and (os.environ.get('XDG_SESSION_TYPE')=='wayland' or not os.environ.get('DISPLAY')):
            raise DiveError('An X11 desktop is required on Linux (Wayland is not supported)')
        try:
            import pyautogui as gui
            self.gui=gui; gui.FAILSAFE=True; gui.PAUSE=0.02
        except Exception: raise DiveError('Native desktop unavailable; check display and OS permissions') from None
    def target(self):
        try:
            if self.windows:
                hwnd=self.windows.foreground()
                return 'win:'+str(hwnd) if hwnd else None
            if sys.platform.startswith('linux'):
                from Xlib import display
                d=display.Display()
                try:
                    f=d.get_input_focus().focus
                    if not hasattr(f,'id') or f.id==d.screen().root.id: return None
                    return 'x11:'+str(f.id)
                finally: d.close()
            if sys.platform=='darwin':
                from AppKit import NSWorkspace
                import Quartz
                app=NSWorkspace.sharedWorkspace().frontmostApplication()
                if app is None: return None
                pid=app.processIdentifier()
                wins=Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly,Quartz.kCGNullWindowID)
                for w in wins or []:
                    if w.get('kCGWindowOwnerPID')==pid and w.get('kCGWindowLayer')==0:
                        return f'mac:{pid}:{w.get("kCGWindowNumber")}'
        except Exception: return None
        return None
    def capture(self, *, encode=True, max_edge=None):
        try:
            display_size = tuple(self.gui.size())
            origin = (0,0)
            hwnd = self.windows.foreground() if self.windows else None
            bounds = self.windows.client_bounds(hwnd, display_size) if self.windows else None
            im=ImageGrab.grab()
            if im.size != display_size or tuple(self.gui.size()) != display_size:
                raise DiveError('Screen and input coordinates differ; scaling or multiple displays unsupported')
            if bounds is not None:
                if self.windows.foreground() != hwnd or self.windows.client_bounds(hwnd, display_size) != bounds:
                    raise DiveError('Foreground window moved or changed during capture')
                im = im.crop(bounds)
                self.windows.mask_corners(im, hwnd)
                origin = bounds[:2]
            edge = self.max_edge if max_edge is None else max_edge
            return Frame.make(im,edge,encode=encode,profile=self.profile,
                              origin=origin,display_size=display_size)
        except DiveError: raise
        except Exception: raise DiveError('Screen capture failed; check OS permissions') from None
    def open_app(self, app):
        from .launcher import launch
        launch(app)
    def open_verified(self,app,cancelled):
        from .launcher import launch
        launch(app,cancelled=cancelled)

    def create_orrery(self, spec, *, cancelled):
        from .blender_job import build_orrery
        return build_orrery(spec, executable=self.blender, output=self.blender_output, cancelled=cancelled)
    def review_workflow(self, spec, *, cancelled):
        from .workflows import review
        return review(spec, notes_output=self.notes_output, blender_output=self.blender_output, cancelled=cancelled)
    def run_workflow(self, reviewed, *, cancelled):
        from .workflows import Note, SceneAssembly
        if isinstance(reviewed.spec, Note):
            from .notepad_job import save_note
            return save_note(reviewed, cancelled=cancelled)
        if isinstance(reviewed.spec, SceneAssembly):
            from .scene_plan import run
            return run(reviewed, executable=self.blender, cancelled=cancelled)
        from .blender_job import rename_mesh_and_export
        return rename_mesh_and_export(reviewed, executable=self.blender, cancelled=cancelled)
    def locate_accessible_label(self, frame, target, label):
        if not self.windows:
            return None
        hwnd = self.windows.foreground()
        if not hwnd or f'win:{hwnd}' != target:
            raise DiveError('Foreground window changed')
        from .accessibility import locate
        action = locate(frame, hwnd, label)
        if self.windows.foreground() != hwnd:
            raise DiveError('Foreground window changed during label lookup')
        return action
    def execute(self, action, size):
        return self.execute_cancellable(action,size,lambda:False)
    def execute_cancellable(self, action, frame, cancelled):
        if not isinstance(frame, Frame):
            frame = Frame('',frame,b'','')
        a=validate_action({k:v for k,v in asdict(action).items() if v is not None})
        g=self.gui
        size = frame.size
        display_size = frame.display_size or size
        if tuple(g.size()) != display_size: raise DiveError('Display changed')
        try:
            if cancelled(): raise DiveError('Cancelled')
            if self.windows and frame.display_size is not None:
                x, y = frame.origin
                bounds = self.windows.client_bounds(self.windows.foreground(), display_size)
                if bounds != (x, y, x + size[0], y + size[1]):
                    raise DiveError('Foreground window moved; request again')
            if a.kind in ('click','point'):
                x=frame.origin[0]+round(a.x*(size[0]-1)/1000)
                y=frame.origin[1]+round(a.y*(size[1]-1)/1000)
                if (x,y) in g.FAILSAFE_POINTS: raise DiveError('Corner fail-safe active')
                if a.kind=='point':
                    import time
                    start=last=tuple(g.position())
                    for i in range(1,17):
                        if cancelled(): raise DiveError('Stopped')
                        if tuple(g.position())!=last: raise DiveError('Pointer taken over.')
                        t=i/16
                        t=t*t*(3-2*t)
                        last=(round(start[0]+t*(x-start[0])),round(start[1]+t*(y-start[1])))
                        g.moveTo(*last,_pause=False)
                        time.sleep(.016)
                    if tuple(g.position())!=(x,y): raise DiveError('Pointer position not verified.')
                else:
                    if self.windows: self.windows.require_foreground_at(x,y)
                    if cancelled(): raise DiveError('Cancelled')
                    g.click(x,y)
            elif a.kind=='scroll':
                if self.windows: self.windows.require_foreground_at(*g.position())
                if cancelled(): raise DiveError('Cancelled')
                if self.windows:
                    g.failSafeCheck()
                    self.windows.scroll(a.amount)
                else:
                    g.scroll(a.amount)
            elif a.kind=='press':
                if '+' in a.key: g.hotkey(*a.key.split('+'))
                else: g.press(a.key)
            elif a.kind=='type':
                if not self.windows and not a.text.isascii():
                    raise DiveError('Native Unicode typing currently requires Windows.')
                for i in range(0,len(a.text),8):
                    if cancelled(): raise DiveError('Typing interrupted; inspect partial result')
                    chunk = a.text[i:i+8]
                    if self.windows:
                        g.failSafeCheck()
                        self.windows.write(chunk)
                    else:
                        g.write(chunk,interval=0.01)
        except g.FailSafeException: raise DiveError('Pointer corner stop') from None
        except DiveError: raise
        except Exception: raise DiveError('Native action failed or was interrupted; inspect desktop before retrying') from None
