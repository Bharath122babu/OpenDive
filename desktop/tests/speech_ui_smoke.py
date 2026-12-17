"""Exercise Windows speech with in-memory audio, without a microphone or network."""
import tkinter as tk
import time
from unittest.mock import patch
from opendive import speech
from opendive.ui import App

def main():
    script = """
$stream=[IO.MemoryStream]::new()
$s=[System.Speech.Synthesis.SpeechSynthesizer]::new()
$s.SetOutputToWaveStream($stream)
$s.Speak([Console]::In.ReadToEnd())
$s.SetOutputToNull()
$stream.Position=0
""" + speech._LISTEN.replace('$r.SetInputToDefaultAudioDevice()', '$r.SetInputToWaveStream($stream)')
    transcript = speech.run(script,'open calculator')
    assert transcript.lower() == 'open calculator', transcript
    root=tk.Tk()
    app=App(root,object())
    try:
        root.update()
        print('Idle',root.winfo_geometry())
        assert root.winfo_height()==54 and not app.panel.winfo_ismapped()
        with patch.object(speech,'listen',return_value=transcript), patch.object(speech,'speak') as say:
            app.voice_btn.invoke()
            deadline=time.monotonic()+4
            while time.monotonic()<deadline and not say.called:
                root.update()
                time.sleep(.02)
            root.update()
            assert app.proposal.action.app=='calculator'
            assert app.approve_btn.winfo_ismapped() and say.called
            print('Review',root.winfo_geometry(),say.call_args.args[0])
            app.stop()
            assert app.proposal is None and app.silence.is_set()
            app.toggle_panel()
            root.update()
            assert root.winfo_height()==54
    finally:
        app.close()

if __name__=='__main__':
    main()
