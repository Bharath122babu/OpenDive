"""Win32 display and input helpers used by the desktop backend."""

import ctypes
import struct
import threading
from ctypes import wintypes

from .core import DiveError


class KeyboardInput(ctypes.Structure):
    _fields_ = [
        ('virtual_key', wintypes.WORD), ('scan_code', wintypes.WORD),
        ('flags', wintypes.DWORD), ('time', wintypes.DWORD),
        ('extra_info', ctypes.c_size_t),
    ]


class MouseInput(ctypes.Structure):
    _fields_ = [
        ('x', wintypes.LONG), ('y', wintypes.LONG), ('data', wintypes.DWORD),
        ('flags', wintypes.DWORD), ('time', wintypes.DWORD),
        ('extra_info', ctypes.c_size_t),
    ]


class InputData(ctypes.Union):
    _fields_ = [('keyboard', KeyboardInput), ('mouse', MouseInput)]


class Input(ctypes.Structure):
    _fields_ = [('kind', wintypes.DWORD), ('data', InputData)]


class WindowsDesktop:
    def __init__(self):
        self.user32 = ctypes.WinDLL('user32', use_last_error=True)
        self.user32.GetForegroundWindow.restype = wintypes.HWND
        self.user32.WindowFromPoint.argtypes = [wintypes.POINT]
        self.user32.WindowFromPoint.restype = wintypes.HWND
        self.user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        self.user32.GetAncestor.restype = wintypes.HWND
        self.user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        self.user32.GetClientRect.restype = wintypes.BOOL
        self.user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
        self.user32.ClientToScreen.restype = wintypes.BOOL
        self.user32.GetDpiForWindow.argtypes = [wintypes.HWND]
        self.user32.GetDpiForWindow.restype = wintypes.UINT
        self.user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(Input), ctypes.c_int]
        self.user32.SendInput.restype = wintypes.UINT

    def configure_dpi(self):
        # Set per-monitor v2 before Tk or PyAutoGUI creates a window or picks a DPI mode.
        set_context = getattr(self.user32, 'SetProcessDpiAwarenessContext', None)
        if set_context is not None:
            set_context.argtypes = [wintypes.HANDLE]
            set_context.restype = wintypes.BOOL
            set_context(-4)

    def foreground(self):
        return self.user32.GetForegroundWindow()

    def client_bounds(self, hwnd, display_size):
        rect = wintypes.RECT()
        origin = wintypes.POINT()
        if (not hwnd or not self.user32.GetClientRect(hwnd, ctypes.byref(rect))
                or not self.user32.ClientToScreen(hwnd, ctypes.byref(origin))):
            raise DiveError('Could not identify the foreground window area')
        left, top = max(0, origin.x), max(0, origin.y)
        right = min(display_size[0], origin.x + rect.right)
        bottom = min(display_size[1], origin.y + rect.bottom)
        if right <= left or bottom <= top:
            raise DiveError('The foreground window has no visible area on the primary display')
        return left, top, right, bottom

    def mask_corners(self, image, hwnd):
        # Rounded compositor corners can show changing pixels behind the client area.
        dpi = self.user32.GetDpiForWindow(hwnd) or 96
        edge = min((8 * dpi + 95) // 96, image.width // 2, image.height // 2)
        for x in (0, image.width - edge):
            for y in (0, image.height - edge):
                image.paste((32,32,32), (x, y, x + edge, y + edge))

    def last_input(self):
        # Windows supplies a timestamp only. No keystrokes or cursor history are recorded.
        class LastInput(ctypes.Structure):
            _fields_ = [('size', wintypes.UINT), ('tick', wintypes.DWORD)]
        value=LastInput()
        value.size=ctypes.sizeof(value)
        if not self.user32.GetLastInputInfo(ctypes.byref(value)):
            raise DiveError('Could not check for manual input')
        return value.tick

    def require_foreground_at(self, x, y):
        hwnd = self.user32.WindowFromPoint(wintypes.POINT(x, y))
        if not hwnd or self.user32.GetAncestor(hwnd, 2) != self.foreground():
            raise DiveError('Pointer is outside the approved foreground window')

    def write(self, text):
        # Unicode key events preserve the requested characters across keyboard layouts.
        code_units = tuple(unit for (unit,) in struct.iter_unpack('<H', text.encode('utf-16-le')))
        events = (Input * (2 * len(code_units)))()
        for index, unit in enumerate(code_units):
            events[2 * index].kind = events[2 * index + 1].kind = 1
            events[2 * index].data.keyboard = KeyboardInput(0, unit, 0x0004)
            events[2 * index + 1].data.keyboard = KeyboardInput(0, unit, 0x0006)
        if self.user32.SendInput(len(events), events, ctypes.sizeof(Input)) != len(events):
            raise DiveError('Windows blocked typing or only accepted part of it; inspect the target')

    def scroll(self, amount):
        event = Input()
        event.data.mouse = MouseInput(0, 0, amount * 120, 0x0800)
        if self.user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(Input)) != 1:
            raise DiveError('Windows blocked scroll input')


class StopHotkey:
    """Register Ctrl+Alt+Esc on a thread that owns only the hotkey message queue."""

    def __init__(self, stop):
        self.stop = stop
        self.ready = threading.Event()
        self.shutdown = threading.Event()
        self.registered = False
        self.thread = threading.Thread(target=self.listen, daemon=True)
        self.thread.start()
        self.ready.wait(0.25)

    def listen(self):
        user32 = ctypes.WinDLL('user32')
        hotkey_message = 0x0312
        alt_control_no_repeat = 0x4003
        escape = 0x1B
        self.registered = bool(user32.RegisterHotKey(None, 1, alt_control_no_repeat, escape))
        self.ready.set()
        if not self.registered:
            return
        message = wintypes.MSG()
        try:
            while not self.shutdown.is_set():
                if user32.PeekMessageW(ctypes.byref(message), None, hotkey_message, hotkey_message, 1):
                    self.stop()
                self.shutdown.wait(0.02)
        finally:
            user32.UnregisterHotKey(None, 1)

    def close(self):
        self.shutdown.set()
        self.thread.join(timeout=0.1)
