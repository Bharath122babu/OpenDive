"""Opt-in interactive Windows smoke test. Input goes to this script's fixture only."""

import argparse
import json
import statistics
import sys
import time
import tkinter as tk
from unittest.mock import patch

from opendive.core import DiveError, Engine
from opendive.launcher import resolve
from opendive.native import Desktop
from opendive.ui import App


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--interactive', action='store_true', required=True)
    parser.parse_args()
    if sys.platform != 'win32':
        parser.error('Windows required')

    desktop = Desktop()
    initial_pointer = desktop.gui.position()
    fixture = tk.Tk()
    fixture.title('OpenDive Windows test fixture')
    fixture.attributes('-topmost', True)
    fixture.geometry('480x300+40+40')
    clicks, presses, wheels = [], [], []
    button = tk.Button(fixture, text='Test button', command=lambda: clicks.append(True))
    button.place(x=40, y=40, width=150, height=48)
    entry = tk.Entry(fixture, insertofftime=0)
    entry.place(x=40, y=120, width=380, height=40)
    entry.bind('<Return>', lambda event: presses.append(True))
    entry.bind('<MouseWheel>', lambda event: wheels.append(event.delta))
    fixture.update()
    root_hwnd = desktop.windows.user32.GetAncestor(fixture.winfo_id(), 2)
    target = f'win:{root_hwnd}'
    engine = Engine(desktop)
    results = {}

    def paint():
        fixture.update()
        time.sleep(0.08)
        fixture.update()

    def until(condition, timeout=3):
        deadline = time.monotonic() + timeout
        while not condition() and time.monotonic() < deadline:
            fixture.update()
            time.sleep(0.005)
        assert condition(), f'Expected native event or UI state did not arrive (foreground {desktop.target()}, fixture {target})'

    def focus():
        fixture.lift()
        entry.focus_force()
        paint()
        def focused():
            if desktop.target() == target:
                return True
            entry.focus_force()
            return False
        until(focused)

    def center(widget):
        return (widget.winfo_rootx() + widget.winfo_width() // 2,
                widget.winfo_rooty() + widget.winfo_height() // 2)

    def proposal(command):
        assert desktop.target() == target, 'Test fixture lost focus'
        # Let Windows finish the fixture's focus animation before proposing. The
        # production approval still checks the exact captured pixels.
        prior = None
        stable_since = time.monotonic()
        proposal_deadline = stable_since + 2
        while time.monotonic() - stable_since < 0.20:
            fixture.update()
            frame = desktop.capture()
            if prior is None or frame.digest != prior.digest:
                stable_since = time.monotonic()
            prior = frame
            if time.monotonic() > proposal_deadline:
                raise AssertionError('The Windows test fixture did not settle')
            time.sleep(0.05)
        return engine.plan(command, frame=prior, target=target)

    def reject(planned, message):
        try:
            engine.approve(planned)
        except DiveError as error:
            assert message in str(error), str(error)
        else:
            raise AssertionError(f'Expected rejection: {message}')

    panel = None
    app = None
    try:
        focus()
        desktop.gui.moveTo(*center(entry))
        paint()
        frame = desktop.capture()
        width, height = frame.size
        results['primary_pixels'] = frame.display_size
        results['captured_window_pixels'] = frame.size
        x, y = center(button)
        x_pct = round(1000 * (x - frame.origin[0]) / (width - 1))
        y_pct = round(1000 * (y - frame.origin[1]) / (height - 1))
        click = f'click {x_pct} {y_pct}'
        planned = proposal(click)
        assert not clicks
        engine.approve(planned)
        until(lambda: len(clicks) == 1)
        reject(planned, 'No current proposal')
        results['approved_click_and_duplicate_rejection'] = True

        focus()
        planned = proposal(click)
        button.configure(text='Changed')
        paint()
        reject(planned, 'Screen changed')
        assert len(clicks) == 1
        results['changed_screen_rejection'] = True

        desktop.gui.moveTo(10, 10)
        planned = proposal('scroll down')
        reject(planned, 'outside the approved foreground window')
        results['out_of_window_scroll_rejection'] = True

        planned = proposal(click)
        fixture.geometry('+55+55')
        paint()
        reject(planned, 'Screen changed')
        fixture.geometry('+40+40')
        paint()
        results['moved_window_rejection'] = True

        planned = proposal('press enter')
        other = tk.Toplevel(fixture)
        other.geometry('300x150+580+40')
        other.attributes('-topmost', True)
        other.focus_force()
        paint()
        assert desktop.target() != target
        reject(planned, 'Foreground window changed')
        other.destroy()
        assert not presses
        results['changed_foreground_rejection'] = True

        focus()
        sample = 'OpenDive QA !@#$%^&*()_+ {}:"<>?~ Café ✓ 🚀'
        engine.approve(proposal(f'type {sample}'))
        until(lambda: entry.get() == sample)
        engine.approve(proposal('press enter'))
        until(lambda: len(presses) == 1)
        desktop.gui.moveTo(*center(entry))
        paint()
        engine.approve(proposal('scroll down 2'))
        until(lambda: bool(wheels))
        assert sum(wheels) < 0
        results['typing_punctuation_key_and_scroll'] = True
        results['typing_unicode_including_surrogate_pair'] = True

        durations = []
        for _ in range(15):
            planned = proposal(click.replace('click', 'point', 1))
            start = time.perf_counter()
            engine.approve(planned)
            durations.append((time.perf_counter() - start) * 1000)
        results['approval_to_pointer_dispatch_ms'] = {
            'samples': len(durations), 'median': round(statistics.median(durations), 1),
            'maximum': round(max(durations), 1),
        }

        # Exercise the Tk approval flow. The fixture remains the only click target.
        panel = tk.Toplevel(fixture)
        app = App(panel, desktop)
        panel.update()
        app.text.focus_force()
        paint()
        app.text.insert('1.0', click)
        app.prepare()
        focus()
        until(lambda: app.proposal is not None)
        assert app.proposal.target == target, (app.proposal.target, target)
        assert len(clicks) == 1
        with patch('opendive.ui.messagebox.askyesno', return_value=True):
            started = time.perf_counter()
            app.approve()
            focus()
            until(lambda: not app.active())
            assert len(clicks) == 2, app.status.get()
            results['tk_approval_to_click_ms'] = round((time.perf_counter() - started) * 1000, 1)
        until(lambda: not app.active())
        app.text.delete('1.0', 'end')
        app.text.insert('1.0', click)
        app.prepare()
        app.stop()
        assert app.proposal is None and not app.active() and len(clicks) == 2
        results['tk_prepare_approve_and_stop'] = True
        assert app.stop_hotkey and app.stop_hotkey.registered, 'Ctrl+Alt+Esc was unavailable'
        app.prepare()
        focus()
        started = time.perf_counter()
        desktop.gui.hotkey('ctrl','alt','esc')
        until(lambda: app.status.get().startswith('Stopped') and not app.active())
        assert len(clicks) == 2 and app.proposal is None
        results['global_stop_with_fixture_foreground_ms'] = round((time.perf_counter() - started) * 1000, 1)

        results['installed_launch_targets'] = [resolve(name)[0] for name in ('calculator', 'editor')]
        print(json.dumps(results, indent=2))
    finally:
        if app is not None and panel.winfo_exists():
            app.close()
        elif panel is not None and panel.winfo_exists():
            panel.destroy()
        fixture.destroy()
        if desktop.gui.position() not in desktop.gui.FAILSAFE_POINTS:
            desktop.gui.moveTo(*initial_pointer)


if __name__ == '__main__':
    main()
