from unittest import TestCase
from unittest.mock import Mock, patch
from types import SimpleNamespace
from PIL import Image
from opendive.core import Engine, Frame, DiveError
from opendive.session import outline, Dialogue, repair, steps, execute_steps, position


class Desktop:
    def __init__(self):
        self.cursor=(100,100)
        self.gui=SimpleNamespace(position=lambda:self.cursor)
        self.executed=[]
        self.frame=Frame.make(Image.new('RGB',(400,200)),origin=(20,40),display_size=(800,600))

    def target(self): return 'fixture'
    def capture(self,**kwargs): return self.frame
    def execute(self,action,size):
        self.executed.append(action)
        if action.kind=='point':
            self.cursor=position(self.frame,action)


class AssistantTests(TestCase):
    def test_voice_repairs(self):
        self.assertEqual(repair('Press enter, actually press tab.'),('ready','press tab'))
        self.assertEqual(repair('Open calculator then...')[0],'unfinished')
        for phrase in ['click save, wait', 'cancel', 'please stop.', 'do not click']:
            self.assertEqual(repair(phrase)[0],'cancel')
        self.assertEqual(repair('click if ready')[0],'review')

    def test_memory(self):
        d=Dialogue()
        for i in range(7): d.remember(str(i),'reply')
        self.assertEqual(len(d.pairs),4)
        self.assertEqual(d.pairs[0][0],'3')
        provider=Mock()
        provider.ask.return_value='{"message":"answer","action":null}'
        Engine(Desktop(),provider).plan('Explain',cloud=True,context=d.context())
        self.assertIn('reply',provider.ask.call_args.args[1])
        d.clear()
        self.assertEqual(d.context(),'')

    def test_sequence_parser(self):
        self.assertEqual(steps('scroll down then press tab'),['scroll down','press tab'])
        self.assertEqual(len(steps('type hello then press tab')),1)
        with self.assertRaises(DiveError): steps(' then '.join(['scroll up']*7))

    def run_steps(self,commands,automatic=True,cancelled=lambda:False):
        self.desktop=Desktop()
        engine=Engine(self.desktop)
        p=engine.plan(commands[0],frame=self.desktop.frame,target='fixture')
        with patch('opendive.session.time.sleep'):
            return execute_steps(engine,p,commands,automatic,cancelled)

    def test_pointer_sequence(self):
        r=self.run_steps(['point 100 200','point 1000 1000'])
        self.assertTrue(r.verified)
        self.assertEqual((r.completed,self.desktop.cursor),(2,(419,239)))

    def test_unchanged_does_not_retry(self):
        r=self.run_steps(['scroll down','scroll down'])
        self.assertFalse(r.verified)
        self.assertEqual(len(self.desktop.executed),1)

    def test_cancellation(self):
        self.run_steps(['point 50 50','point 55 55'],cancelled=lambda:True)
        self.assertFalse(self.desktop.executed)

    def test_approval_boundary(self):
        r=self.run_steps(['point 20 20','press enter'])
        self.assertEqual(len(self.desktop.executed),1)
        self.assertFalse(r.verified)
        r=self.run_steps(['point 20 20','point 40 40'],False)
        self.assertEqual(r.completed,1)


    def test_model_draft(self):
        model=Mock()
        model.ask.return_value='{"steps":["scroll down","find label Help"]}'
        self.assertEqual(outline(model,'scroll down and look for Help'),'scroll down then find label Help')
        for response in ('{"steps":["scroll up","click label Delete"]}',
                         '{"steps":["type example","press tab"]}', '{"steps":["press enter"]}'):
            model.ask.return_value=response
            with self.assertRaises(DiveError):
                outline(model,'scroll down and look for Help')

    def test_user_input_interrupts(self):
        desktop=Desktop()
        desktop.windows=Mock()
        desktop.windows.last_input.side_effect=[10,11]
        engine=Engine(desktop)
        first=engine.plan('point 100 100',frame=desktop.frame,target='fixture')
        with patch('opendive.session.time.sleep'):
            result=execute_steps(engine,first,['point 100 100','point 200 200'],True,lambda:False)
        self.assertEqual(len(desktop.executed),1)
        self.assertFalse(result.verified)
