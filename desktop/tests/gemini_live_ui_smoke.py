"""Check the Tk Gemini Live approval flow without accessing a microphone or network."""

import json
import time
import tkinter as tk
from unittest.mock import patch

from PIL import Image

from opendive.core import Frame
from opendive.gemini_live import LiveReply
from opendive.orrery import Orrery
from opendive.ui import App


class Backend:
    def __init__(self):
        self.created = []

    def target(self):
        return 'synthetic-window'

    def capture(self, *, max_edge):
        return Frame.make(Image.new('RGB', (480, 360), 'blue'), max_edge)

    def create_orrery(self, spec, *, cancelled):
        self.created.append(spec)
        raise AssertionError('Smoke test does not approve creation')


class Live:
    def __init__(self):
        self.attempted = []

    def talk(self, *, window_frame, cancelled, on_phase):
        self.attempted.append(window_frame is not None)
        if window_frame is not None:
            mime, image = window_frame()
            assert mime.startswith('image/') and image
        return LiveReply('Draft is ready.', Orrery(3, 'ice', 35, 202))


root = tk.Tk()
backend, live = Backend(), Live()
app = App(root, backend, live=live)


def until(condition):
    deadline = time.monotonic() + 5
    while not condition() and time.monotonic() < deadline:
        root.update()
        time.sleep(.015)
    assert condition(), app.status.get()


try:
    with patch('opendive.ui.messagebox.askyesno', return_value=False):
        app.start_live()
    assert not live.attempted
    app.live_window.set(True)
    app.start_live()
    until(lambda: app.live_staged is not None)
    assert not live.attempted and app.preview.image is not None
    with patch('opendive.ui.messagebox.askyesno', return_value=True):
        app.start_live()
        until(lambda: app.proposal is not None and not app.active())
    assert live.attempted == [True]
    assert app.proposal.action.orrery == Orrery(3, 'ice', 35, 202)
    assert not backend.created
    app.stop()
    assert app.proposal is None and app.live_staged is None
    print(json.dumps({'review_required': True, 'voice_draft_requires_separate_approval': True,
                      'stopping_discards_pending_draft': True}))
finally:
    app.close()
