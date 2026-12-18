"""Resolve installed Windows desktop programs by name, never by shell input."""
import os
from pathlib import Path
import re
import sys
import time
from .core import DiveError

# These are product names for the installed-app index, not task scripts.
PRODUCTS = {'google chrome':'chrome','microsoft edge':'msedge','edge':'msedge',
            'firefox':'firefox','visual studio code':'code','vs code':'code',
            'vscode':'code','word':'winword','powerpoint':'powerpnt',
            'file explorer':'explorer','windows explorer':'explorer',
            'paint':'mspaint'}
BLOCKED = {'cmd','powershell','pwsh','regedit','mshta','wscript','cscript','rundll32',
           'regsvr32','msiexec','conhost','wt','terminal','python','pythonw','node'}


def installed():
    if sys.platform!='win32':
        return {}
    import winreg
    roots=[Path(os.environ[k]).resolve() for k in ('ProgramFiles','ProgramFiles(x86)','LOCALAPPDATA')
           if os.environ.get(k)]
    result={}
    def register(path):
        try:
            if not path.is_absolute() or str(path).startswith('\\\\') or path.suffix.lower()!='.exe':
                return
            name=path.stem.casefold()
            if name in BLOCKED or not re.fullmatch(r'[a-z0-9][a-z0-9 ._-]{0,54}',name):
                return
            if not any(path.is_relative_to(root) for root in roots):
                return
            if path.is_file() and any(path.resolve().is_relative_to(root) for root in roots):
                result.setdefault(name,str(path))
        except (OSError,ValueError):
            return
    for root in roots:
        for item in ('Google/Chrome/Application/chrome.exe','Microsoft/Edge/Application/msedge.exe',
                     'Mozilla Firefox/firefox.exe','Programs/Microsoft VS Code/Code.exe'):
            register(root/item)
    for hive in (winreg.HKEY_LOCAL_MACHINE,winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive,r'SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths') as index:
                for i in range(min(400,winreg.QueryInfoKey(index)[0])):
                    try:
                        with winreg.OpenKey(index,winreg.EnumKey(index,i)) as key:
                            value,kind=winreg.QueryValueEx(key,None)
                            if kind in (winreg.REG_SZ,winreg.REG_EXPAND_SZ):
                                register(Path(os.path.expandvars(value.strip('"'))))
                    except OSError:
                        continue
        except OSError:
            continue
    result['explorer']=str(Path(os.environ['SystemRoot'])/'explorer.exe')
    return result


def split_request(text):
    """Return a resolved application plus the remaining free-form goal, if any."""
    from .launcher import ALIASES
    match=re.fullmatch(r'(?:(?:could|can|would) you )?(?:please )?(?:open|start|launch|bring up|switch to|pull up)\s+(.+)',text.strip(),re.I)
    if not match:
        return None
    parts=re.split(r'\s*(?:,\s*(?:(?:and )?then |and )?|\s+(?:and then|then|and|to)\s+)',match[1],1,flags=re.I)
    name=re.sub(r'\s+(?:please|for me)$','',parts[0].strip().rstrip('.?!'),flags=re.I).casefold()
    if not re.fullmatch(r'[a-z0-9][a-z0-9 ._-]{0,54}',name):
        return None
    key=ALIASES.get(name) or PRODUCTS.get(name,name)
    if key not in ALIASES.values() and key not in installed():
        return None
    return key, parts[1].strip() if len(parts)>1 else ''


def foreground_exe():
    import ctypes
    from ctypes import wintypes as w
    user=ctypes.WinDLL('user32')
    kernel=ctypes.WinDLL('kernel32')
    user.GetForegroundWindow.restype=w.HWND
    user.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)]
    kernel.OpenProcess.restype=w.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes=[w.HANDLE,w.DWORD,w.LPWSTR,ctypes.POINTER(w.DWORD)]
    kernel.CloseHandle.argtypes=[w.HANDLE]
    pid=w.DWORD()
    user.GetWindowThreadProcessId(user.GetForegroundWindow(),ctypes.byref(pid))
    handle=kernel.OpenProcess(0x1000,False,pid)
    if not handle: return None
    try:
        buf=ctypes.create_unicode_buffer(32768)
        length=w.DWORD(len(buf))
        if kernel.QueryFullProcessImageNameW(handle,0,buf,ctypes.byref(length)):
            return Path(buf.value)
    finally:
        kernel.CloseHandle(handle)


def confirm_window(app,cancelled):
    """Resolve packaged Windows launchers before any desktop observation."""
    from .launcher import resolve
    expected=Path(resolve(app)[0])
    packages={'editor':('notepad.exe','microsoft.windowsnotepad_'),
              'calculator':('calculatorapp.exe','microsoft.windowscalculator_')}
    end=time.monotonic()+7
    while time.monotonic()<end:
        if cancelled(): raise DiveError('Cancelled')
        current=foreground_exe()
        if current and current==expected:
            return current
        if current and app in packages:
            exe,prefix=packages[app]
            store=Path(os.environ['ProgramFiles'])/'WindowsApps'
            if (current.name.casefold()==exe and current.is_relative_to(store) and
                    current.relative_to(store).parts[0].casefold().startswith(prefix)):
                return current
        time.sleep(.12)
    raise DiveError('Could not confirm the requested app. Select its window and repeat the remaining request.')


def wait_open(executable,cancelled):
    end=time.monotonic()+7
    while time.monotonic()<end:
        if cancelled(): raise DiveError('Stopped waiting for the app.')
        current=foreground_exe()
        if current and current==Path(executable):
            return
        time.sleep(.1)
    raise DiveError('The app was launched but its window could not be verified. Check the taskbar.')
