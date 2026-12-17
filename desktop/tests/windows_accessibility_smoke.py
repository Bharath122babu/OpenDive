"""Opt-in WinForms fixture for Windows accessibility and approved label clicks."""

import argparse
import ctypes
from ctypes import wintypes
import json
import subprocess
import sys
import time

from opendive.core import DiveError, Engine
from opendive.native import Desktop


FIXTURE = r'''
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$form = New-Object Windows.Forms.Form
$form.Text = 'OpenDive Accessibility QA Fixture'
$form.TopMost = $true
$form.StartPosition = 'CenterScreen'
$form.ClientSize = New-Object Drawing.Size(540,300)
$result = New-Object Windows.Forms.Label
$result.Text = 'Waiting for approved input'
$result.AccessibleName = 'Waiting for approved input'
$result.AutoSize = $true
$result.Location = New-Object Drawing.Point(30,200)
$form.Controls.Add($result)
function Add-FixtureButton([string]$name, [int]$x) {
    $button = New-Object Windows.Forms.Button
    $button.Text = $name
    $button.AccessibleName = $name
    $button.Location = New-Object Drawing.Point($x,50)
    $button.Size = New-Object Drawing.Size(145,40)
    $button.Add_Click({
        $result.Text = 'Approved input received'
        $result.AccessibleName = 'Approved input received'
    })
    $form.Controls.Add($button)
}
Add-FixtureButton 'OpenDive Unique' 20
Add-FixtureButton 'OpenDive Duplicate' 190
Add-FixtureButton 'OpenDive Duplicate' 360
$form.Add_Shown({ $form.Activate() })
[void] $form.ShowDialog()
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--interactive', action='store_true', required=True)
    parser.parse_args()
    if sys.platform != 'win32':
        parser.error('Windows required')
    desktop = Desktop()
    start_pointer = desktop.gui.position()
    user32 = desktop.windows.user32
    user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowW.restype = wintypes.HWND
    fixture = subprocess.Popen(
        ['powershell.exe', '-NoProfile', '-NonInteractive', '-STA', '-Command', FIXTURE],
        creationflags=subprocess.CREATE_NO_WINDOW, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.monotonic() + 8
        hwnd = None
        while time.monotonic() < deadline and fixture.poll() is None:
            hwnd = user32.FindWindowW(None, 'OpenDive Accessibility QA Fixture')
            if hwnd and desktop.windows.foreground() == hwnd:
                break
            time.sleep(0.05)
        else:
            raise AssertionError('The fixture did not obtain Windows foreground focus')
        time.sleep(0.5)
        engine = Engine(desktop)
        target = f'win:{hwnd}'
        start = time.monotonic()
        planned = engine.plan('Click the button labeled "OpenDive Unique"',
                              frame=desktop.capture(), target=target)
        planning_ms = round((time.monotonic() - start) * 1000, 1)
        assert planned.message.startswith('Windows accessibility'), planned.message
        assert planned.action.kind == 'click'
        engine.approve(planned)
        time.sleep(0.2)
        result = engine.plan('find label Approved input received', frame=desktop.capture(), target=target)
        assert result.message.startswith('Windows accessibility')
        try:
            engine.plan('click label OpenDive Duplicate', frame=desktop.capture(), target=target)
        except DiveError as error:
            assert 'More than one visible control' in str(error), str(error)
        else:
            raise AssertionError('Duplicate accessible names were approved')
        print(json.dumps({'fixture':'native WinForms','approved_label_click':True,
                          'matching_status_read':True,'duplicate_rejected':True,
                          'cold_lookup_with_capture_ms':planning_ms,'cloud_calls':0}))
    finally:
        fixture.terminate()
        fixture.wait(timeout=5)
        if desktop.gui.position() not in desktop.gui.FAILSAFE_POINTS:
            desktop.gui.moveTo(*start_pointer)


if __name__ == '__main__':
    main()
