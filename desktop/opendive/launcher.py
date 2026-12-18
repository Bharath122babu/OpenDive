"""Explicit local application launcher. No arbitrary commands, arguments or model access."""
import os
import subprocess
import sys
from pathlib import Path
from .core import DiveError

ALIASES = {'calculator': 'calculator', 'text editor': 'editor', 'notepad': 'editor'}
LINUX = {'calculator': ('/usr/bin/gnome-calculator','/usr/bin/kcalc','/usr/bin/galculator','/usr/bin/xcalc'),
         'editor': ('/usr/bin/gedit','/usr/bin/kate','/usr/bin/mousepad','/usr/bin/leafpad','/usr/bin/xed','/usr/bin/xedit')}

def resolve(app, *, platform=None, exists=None):
    platform = sys.platform if platform is None else platform
    exists = (lambda p: Path(p).is_file() and os.access(p, os.X_OK)) if exists is None else exists
    if app not in ('calculator','editor'):
        if platform=='win32':
            from .applications import installed
            path=installed().get(app)
            if path and exists(path): return (path,)
        raise DiveError('No supported desktop application with that name was found.')
    if platform == 'win32':
        root = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32'
        options = (str(root / ('calc.exe' if app=='calculator' else 'notepad.exe')),)
    elif platform == 'darwin':
        # Fixed bundle identifiers; no arbitrary paths, URLs or launch arguments.
        if exists('/usr/bin/open'): return ('/usr/bin/open','-b','com.apple.calculator' if app=='calculator' else 'com.apple.TextEdit')
        options = ()
    elif platform.startswith('linux'): options = LINUX[app]
    else: options = ()
    for path in options:
        if exists(path): return (path,)
    raise DiveError('No supported installed app found')

def launch(app, *, cancelled=lambda:False):
    argv = resolve(app)
    try:
        subprocess.Popen(argv, shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    except OSError: raise DiveError('Application launch failed') from None
    if sys.platform=='win32' and app not in ('calculator','editor'):
        from .applications import wait_open
        wait_open(argv[0],cancelled)
