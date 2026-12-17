import json, threading, unittest
from PIL import Image
from opendive.core import Action, Engine, Frame, DiveError, local, parse_response, validate_action

class FakeDesktop:
    def __init__(self): self.frame=Frame.make(Image.new('RGB',(100,100),'white')); self.window='window1'; self.actions=[]
    def capture(self, *, encode=True): return self.frame
    def target(self): return self.window
    def execute(self,a,size): self.actions.append((a,size))
class FakeProvider:
    def __init__(self): self.calls=0
    def ask(self,*args): self.calls+=1; return '{"message":"test","action":{"kind":"click","x":500,"y":500}}'
class Core(unittest.TestCase):
    def setUp(self): self.d=FakeDesktop(); self.p=FakeProvider(); self.e=Engine(self.d,self.p)
    def plan(self, text='scroll down'): return self.e.plan(text,frame=self.d.frame,target=self.d.window,cloud=True)
    def test_zero_api_local_and_once(self):
        p=self.plan(); self.assertEqual(self.p.calls,0); self.assertEqual(self.d.actions,[]); self.e.approve(p); self.assertEqual(len(self.d.actions),1)
        with self.assertRaises(DiveError): self.e.approve(p)
    def test_model_one_action(self):
        p=self.plan('Find the visible button'); self.assertEqual(self.p.calls,1); self.assertFalse(self.d.actions); self.e.approve(p); self.assertEqual(self.d.actions[0][0].kind,'click')
    def test_cancel(self):
        p=self.plan(); self.e.cancel()
        with self.assertRaises(DiveError): self.e.approve(p)
        self.assertFalse(self.d.actions)
    def test_changed_screen(self):
        p=self.plan(); self.d.frame=Frame.make(Image.new('RGB',(100,100),'red'))
        with self.assertRaisesRegex(DiveError,'Screen changed'): self.e.approve(p)
        self.assertFalse(self.d.actions)
    def test_changed_target(self):
        p=self.plan(); self.d.window='window2'
        with self.assertRaisesRegex(DiveError,'Foreground'): self.e.approve(p)
    def test_no_frame(self):
        with self.assertRaises(DiveError): self.e.plan('scroll down')
    def test_no_target(self):
        with self.assertRaises(DiveError): self.e.plan('scroll down',frame=self.d.frame)
    def test_no_api_permission(self):
        with self.assertRaises(DiveError): self.e.plan('What is visible?')
        self.assertEqual(self.p.calls,0)
    def test_expired(self):
        t=[0]; self.e=Engine(self.d,self.p,clock=lambda:t[0]); p=self.plan(); t[0]=31
        with self.assertRaisesRegex(DiveError,'expired'): self.e.approve(p)
    def test_old_proposal(self):
        p=self.plan(); q=self.plan('press tab')
        with self.assertRaises(DiveError): self.e.approve(p)
        self.e.approve(q)
    def test_inflight_cancel(self):
        ready=threading.Event(); release=threading.Event(); errors=[]
        class Slow:
            def ask(self,*a): ready.set(); release.wait(2); return '{"message":"ok","action":null}'
        self.e=Engine(self.d,Slow())
        def run():
            try: self.e.plan('test',cloud=True)
            except DiveError as e: errors.append(str(e))
        th=threading.Thread(target=run); th.start(); self.assertTrue(ready.wait(2)); self.e.cancel(); release.set(); th.join(2); self.assertEqual(errors,['Cancelled or stale response'])
    def test_bad_actions(self):
        for v in [None,[],{'kind':'shell','text':'x'},{'kind':'click','x':True,'y':1},{'kind':'click','x':-1,'y':1},{'kind':'click','x':1,'y':1,'extra':1},{'kind':'press','key':'ctrl+x'},{'kind':'scroll','amount':0},{'kind':'type','text':'a\n'}]:
            with self.subTest(v=v),self.assertRaises(DiveError): validate_action(v)
    def test_json(self):
        for s in ['```json\n{}\n```','{"message":"x","action":null,"action":null}','{"message":2,"action":null}','[]','{"message":"x","action":[]}']:
            with self.subTest(s=s),self.assertRaises(DiveError): parse_response(s)
    def test_exact_parser(self):
        self.assertEqual(local('type Hello World').text,'Hello World'); self.assertIsNone(local('explain scroll down')); self.assertIsNone(local('press ctrl+c'))
    def test_ocr_query(self):
        from opendive.ocr import query
        self.assertEqual(query("find label File"),"File"); self.assertIsNone(query("Find the visible button"))
    def test_frame_compression(self):
        f=Frame.make(Image.new('RGB',(1920,1080),'white')); self.assertEqual(f.size,(1920,1080)); self.assertLess(len(f.payload),50000)
if __name__=='__main__': unittest.main()
