"""Write one reviewed note through the Windows 11 Notepad accessibility API."""

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from .core import DiveError
from .launcher import resolve
from .workflows import WorkflowResult


def save_note(reviewed, *, cancelled):
    target = reviewed.path
    try:
        if cancelled():
            raise DiveError('Notepad workflow stopped.')
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() or target.is_symlink():
            raise DiveError('The approved filename is already in use. Choose a new filename.')
        with tempfile.TemporaryDirectory(prefix='.opendive-note-', dir=target.parent) as work:
            stage = Path(work)
            note = stage / f'OpenDive-{stage.name.rsplit("-", 1)[1]}.txt'
            marker = note.stem
            note.write_text(marker, encoding='utf-8-sig')
            brief = stage / 'request.json'
            brief.write_text(json.dumps({'text': reviewed.spec.text, 'file': str(note)}), encoding='utf-8')
            with (stage / 'worker.log').open('wb') as log:
                with subprocess.Popen(
                    [sys.executable, '-m', 'opendive.notepad_job', str(brief)],
                    stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                ) as process:
                    deadline = time.monotonic() + 16
                    while process.poll() is None:
                        if cancelled() or time.monotonic() >= deadline:
                            process.kill()
                            raise DiveError('Notepad workflow stopped or timed out. No file was published.')
                        time.sleep(0.04)
            if process.returncode:
                error = (stage / 'worker.log').read_text(encoding='utf-8', errors='replace').strip()
                raise DiveError(error or 'Could not verify the Notepad tab. No file was published.')
            if note.read_text(encoding='utf-8-sig') != reviewed.spec.text:
                raise DiveError('The saved note differs from the reviewed text. No file was published.')
            if cancelled():
                raise DiveError('Notepad workflow stopped. No file was published.')
            # Windows rename fails if the destination appeared after review.
            note.rename(target)
        return WorkflowResult(target, f'Notepad saved and verified {target}')
    except FileExistsError as error:
        raise DiveError('The approved filename is already in use. Choose a new filename.') from error
    except (OSError, ValueError) as error:
        raise DiveError('Could not save and verify the Notepad file.') from error


def _write_in_notepad(note, text):
    import uiautomation as ui
    from comtypes import COMError

    subprocess.Popen([*resolve('editor'), str(note)], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    tab_name = rf'^{re.escape(note.name)}(?:\.|$)'

    def selected_tab(window):
        tab = window.TabItemControl(RegexName=tab_name, searchDepth=7)
        pattern = tab.GetSelectionItemPattern() if tab.Exists(0) else None
        if pattern is not None and pattern.IsSelected:
            return tab
        return None

    deadline = time.monotonic() + 7
    window = None
    while time.monotonic() < deadline:
        notepads = {proc.pid for proc in ui.GetProcesses(False) if proc.exeName.casefold() == 'notepad.exe'}
        try:
            for candidate in ui.GetRootControl().GetChildren():
                if candidate.ClassName == 'Notepad' and candidate.ProcessId in notepads and selected_tab(candidate):
                    window = candidate
                    break
        except COMError:
            # Windows can invalidate an element while the new window is appearing.
            pass
        if window is not None:
            break
        time.sleep(0.10)
    if window is None:
        raise DiveError('Could not identify the temporary tab in Windows 11 Notepad.')

    def require_tab():
        tab = selected_tab(window)
        if tab is None:
            raise DiveError('The temporary Notepad tab lost selection. No file was published.')
        return tab

    doc = window.DocumentControl(ClassName='RichEditD2DPT', searchDepth=4)
    if not doc.Exists(1):
        raise DiveError('Notepad did not expose its document control.')
    value = doc.GetValuePattern()
    require_tab()
    if value is None or value.IsReadOnly or value.Value != note.stem:
        raise DiveError('Could not confirm the temporary Notepad document.')
    value.SetValue(text)
    require_tab()
    if value.Value != text:
        raise DiveError('Notepad did not accept the reviewed text.')

    file_menu = window.MenuItemControl(AutomationId='File', searchDepth=6)
    if not file_menu.Exists(1):
        raise DiveError('Notepad did not expose its File menu.')
    file_menu.GetInvokePattern().Invoke()
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        require_tab()
        try:
            save = [control for control, _ in ui.WalkControl(window, maxDepth=8)
                    if control.ClassName == 'MenuFlyoutItem' and control.AcceleratorKey == 'Ctrl+S'
                    and control.IsEnabled and not control.IsOffscreen]
        except COMError:
            save = []
        if len(save) == 1:
            require_tab()
            save[0].GetInvokePattern().Invoke()
            break
        time.sleep(0.05)
    else:
        raise DiveError('Notepad did not expose an enabled Save command.')

    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        try:
            if note.read_text(encoding='utf-8-sig') == text:
                break
        except (OSError, UnicodeError):
            pass
        time.sleep(0.04)
    else:
        raise DiveError('Notepad did not save the expected text.')

    try:
        tab = selected_tab(window)
        if tab is not None and value.Value == text:
            close = tab.ButtonControl(AutomationId='CloseButton', searchDepth=2)
            if close.Exists(0):
                close.GetInvokePattern().Invoke()
    except (COMError, LookupError):
        # Closing the tab is optional once the file has been saved and checked.
        pass


if __name__ == '__main__':
    try:
        request = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
        _write_in_notepad(Path(request['file']), request['text'])
    except DiveError as error:
        print(error)
        raise SystemExit(1)
    except Exception as error:
        print(f'Windows could not complete the Notepad accessibility operations ({type(error).__name__}).')
        raise SystemExit(1)
