import threading, unittest
from unittest.mock import patch
from PIL import Image
from opendive.core import Action, Engine, DiveError, Frame, local, parse_response
from opendive.launcher import resolve, launch
from opendive.providers import Config
from test_core import FakeDesktop, FakeProvider

class Revision(unittest.TestCase):
    def test_app_no_frame_no_model_and_one_approval(self):
        d=FakeDesktop(); p=FakeProvider(); opened=[]; d.open_app=opened.append
        e=Engine(d,p); q=e.plan('Open calculator',cloud=True)
        self.assertEqual(p.calls,0); self.assertIsNone(q.frame); self.assertFalse(opened)
        e.approve(q); self.assertEqual(opened,['calculator'])
        with self.assertRaises(DiveError): e.approve(q)
    def test_app_model_cannot_launch(self):
        with self.assertRaises(DiveError): parse_response('{"message":"x","action":{"kind":"open","app":"calculator"}}')
    def test_exact_allowlist(self):
        self.assertIsNone(local('open calculator --flag')); self.assertIsNone(local('open https://example.com'))
        self.assertEqual(resolve('calculator',platform='linux',exists=lambda p:p=='/usr/bin/xcalc'),('/usr/bin/xcalc',))
        self.assertEqual(resolve('editor',platform='darwin',exists=lambda p:True),('/usr/bin/open','-b','com.apple.TextEdit'))
        with self.assertRaises(DiveError): resolve('editor',platform='linux',exists=lambda p:False)
        with self.assertRaises(DiveError): resolve('terminal',platform='linux',exists=lambda p:True)
        with patch('opendive.launcher.resolve',return_value=('/usr/bin/xcalc',)),patch('opendive.launcher.subprocess.Popen') as pop:
            launch('calculator'); self.assertEqual(pop.call_args.args[0],('/usr/bin/xcalc',)); self.assertFalse(pop.call_args.kwargs['shell'])
    def test_cancel_during_capture(self):
        d=FakeDesktop(); e=Engine(d); q=e.plan('scroll down',frame=d.frame,target=d.window)
        entered=threading.Event(); release=threading.Event(); errs=[]
        def capture(**kwargs): entered.set(); release.wait(2); return d.frame
        d.capture=capture
        def work():
            try: e.approve(q)
            except DiveError as ex: errs.append(str(ex))
        t=threading.Thread(target=work); t.start(); self.assertTrue(entered.wait(2)); e.cancel(); release.set(); t.join(2)
        self.assertFalse(t.is_alive()); self.assertEqual(errs,['Cancelled']); self.assertFalse(d.actions)
    def test_expiry_during_capture(self):
        d=FakeDesktop(); now=[0]; e=Engine(d,clock=lambda:now[0]); p=e.plan('scroll down',frame=d.frame,target=d.window)
        def capture(**kwargs): now[0]=31; return d.frame
        d.capture=capture
        with self.assertRaisesRegex(DiveError,'expired'): e.approve(p)
        self.assertFalse(d.actions)
    def test_profiles_preserve_digest(self):
        im=Image.new('RGB',(640,480),'white'); a=Frame.make(im); b=Frame.make(im,profile='fast')
        self.assertEqual(a.digest,b.digest); self.assertEqual(b.mime,'image/jpeg'); self.assertLessEqual(len(a.payload),len(b.payload))
    def test_matching_pixels_from_a_moved_window_are_rejected(self):
        image = Image.new('RGB', (320,240), 'white')
        desktop = FakeDesktop()
        desktop.frame = Frame.make(image, origin=(10,10), display_size=(1920,1080))
        engine = Engine(desktop)
        proposal = engine.plan('click 500 500', frame=desktop.frame, target=desktop.window)
        desktop.frame = Frame.make(image, origin=(20,10), display_size=(1920,1080))
        with self.assertRaisesRegex(DiveError, 'Screen changed'):
            engine.approve(proposal)
        self.assertFalse(desktop.actions)

    def test_focus_checked_during_typing(self):
        desktop = FakeDesktop()
        engine = Engine(desktop)
        proposal = engine.plan('type test', frame=desktop.frame, target=desktop.window)

        def type_then_lose_focus(action, frame, cancelled):
            self.assertFalse(cancelled())
            desktop.window = 'another window'
            cancelled()

        desktop.execute_cancellable = type_then_lose_focus
        with self.assertRaisesRegex(DiveError, 'Foreground window changed'):
            engine.approve(proposal)

    def test_local_label_click_uses_accessibility_without_ocr_or_provider(self):
        desktop, provider = FakeDesktop(), FakeProvider()
        desktop.locate_accessible_label = lambda frame, target, label: Action('point', 250, 400)
        engine = Engine(desktop, provider)
        with patch('opendive.ocr.locate') as ocr:
            proposal = engine.plan('Click the button labeled "Save"', frame=desktop.frame,
                                   target=desktop.window, cloud=True)
        ocr.assert_not_called()
        self.assertEqual(provider.calls, 0)
        self.assertEqual(proposal.action, Action('click', 250, 400))
        self.assertFalse(desktop.actions)
        engine.approve(proposal)
        self.assertEqual(len(desktop.actions), 1)

    def test_ambiguous_accessible_label_never_falls_back_to_another_action(self):
        desktop = FakeDesktop()
        with patch.object(desktop, 'locate_accessible_label', create=True,
                          side_effect=DiveError('More than one visible control')):
            with patch('opendive.ocr.locate') as ocr:
                with self.assertRaisesRegex(DiveError, 'More than one'):
                    Engine(desktop).plan('find label Save', frame=desktop.frame, target=desktop.window)
        ocr.assert_not_called()

    def test_config_checks(self):
        for opts in ({'vision':'false'},{'max_session_output_tokens':0},{'max_session_request_bytes':3}):
            with self.assertRaises(DiveError): Config('openai','http://127.0.0.1:1','test',**opts)
