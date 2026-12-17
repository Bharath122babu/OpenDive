import json, threading, unittest, os, io, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from PIL import Image
from opendive.core import DiveError, Frame
from opendive.providers import Config, Provider
from opendive.voice import transcribe

REPLY='{"message":"ok","action":null}'
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_POST(self):
        n=int(self.headers.get('Content-Length',0)); body=self.rfile.read(n); self.server.requests.append((self.path,dict(self.headers),body))
        if self.path=='/redirect': self.send_response(302); self.send_header('Location','/openai'); self.end_headers(); return
        if self.path=='/huge': data=b'x'*300000
        elif self.path=='/error': self.send_response(429); self.end_headers(); return
        elif self.path=='/bad': data=b'not json'
        elif self.path=='/whisper': data=json.dumps({'text':'hello'}).encode()
        elif self.path=='/responses': data=json.dumps({'status':'completed','output':[{'type':'message','role':'assistant','content':[{'type':'output_text','text':REPLY}]}],'usage':{'input_tokens':12,'output_tokens':3}}).encode()
        elif self.path=='/anthropic': data=json.dumps({'content':[{'type':'text','text':REPLY}],'usage':{'input_tokens':12,'output_tokens':3}}).encode()
        elif self.path=='/gemini/incomplete': data=json.dumps({'candidates':[{'finishReason':'MAX_TOKENS'}],'usageMetadata':{'promptTokenCount':12,'thoughtsTokenCount':17}}).encode()
        elif self.path.startswith('/gemini/'): data=json.dumps({'candidates':[{'content':{'parts':[{'text':REPLY}]}}],'usageMetadata':{'promptTokenCount':12,'candidatesTokenCount':3}}).encode()
        elif self.path=='/no-usage': data=json.dumps({'choices':[{'message':{'content':REPLY}}]}).encode()
        else: data=json.dumps({'choices':[{'message':{'content':REPLY}}],'usage':{'prompt_tokens':12,'completion_tokens':3}}).encode()
        self.send_response(200); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(data))); self.end_headers()
        try: self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError): pass

class Providers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler); cls.server.requests=[]; cls.base='http://127.0.0.1:'+str(cls.server.server_port); cls.th=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.th.start()
    @classmethod
    def tearDownClass(cls): cls.server.shutdown(); cls.server.server_close(); cls.th.join()
    def setUp(self): self.server.requests.clear(); self.frame=Frame.make(Image.new('RGB',(320,320),'white')); self.ps=[]
    def tearDown(self):
        for p in self.ps: p.close()
    def make(self,proto='openai',path='/openai',**kw):
        p=Provider(Config(proto,self.base+path,'test',**kw)); self.ps.append(p); return p
    def test_all_three_dialects(self):
        for proto,path in [('openai','/openai'),('anthropic','/anthropic'),('gemini','/gemini/{model}')]:
            with self.subTest(proto=proto):
                p=self.make(proto,path); self.assertEqual(p.ask('system','request',self.frame),REPLY); self.assertEqual(p.usage.input_tokens,12); self.assertEqual(p.usage.output_tokens,3); self.assertEqual(p.usage.unknown_usage,0)
                body=json.loads(self.server.requests[-1][2]); self.assertIn('data' if proto=='anthropic' else 'inline_data' if proto=='gemini' else 'image_url',json.dumps(body))
    def test_responses(self):
        p=self.make('responses','/responses'); self.assertEqual(p.ask('system','request',self.frame),REPLY)
        body=json.loads(self.server.requests[-1][2]); self.assertFalse(body['store']); self.assertEqual(body['input'][0]['content'][1]['type'],'input_image'); self.assertEqual(p.usage.input_tokens,12)
    def test_new_budgets(self):
        p=self.make(max_session_output_tokens=512); p.ask('s','r')
        with self.assertRaises(DiveError): p.ask('s','r')
        self.assertEqual(p.usage.reserved_output_tokens,512); self.assertEqual(p.usage.request_bytes,len(self.server.requests[-1][2]))
        p=self.make(max_session_request_bytes=1024)
        with self.assertRaises(DiveError): p.ask('s','r'*2000)
        self.assertEqual(p.usage.calls,0)
    def test_text_only_capability(self):
        p=self.make(vision=False)
        with self.assertRaises(DiveError): p.ask('s','r',self.frame)
        self.assertEqual(p.usage.calls,0)
        p.ask('s','r'); self.assertEqual(p.usage.calls,1)
    def test_text_only(self):
        p=self.make(); p.ask('system','request'); self.assertNotIn('image_url',self.server.requests[-1][2].decode()); self.assertEqual(p.usage.image_bytes,0)
    def test_chat_json_mode(self):
        provider = self.make(chat_json_mode=True)
        provider.ask('system', 'request', self.frame)
        self.assertEqual(json.loads(self.server.requests[-1][2])['response_format'], {'type':'json_object'})
    def test_budget(self):
        p=self.make(max_calls=1); p.ask('s','r');
        with self.assertRaises(DiveError): p.ask('s','r')
        self.assertEqual(len(self.server.requests),1)
    def test_image_budget(self):
        p=self.make(max_image_bytes=1)
        with self.assertRaises(DiveError): p.ask('s','r',self.frame)
        self.assertEqual(len(self.server.requests),0)
    def test_session_image_budget(self):
        p=self.make(max_session_image_bytes=len(self.frame.payload)); p.ask('s','r',self.frame)
        with self.assertRaises(DiveError): p.ask('s','r',self.frame)
        self.assertEqual(len(self.server.requests),1)
    def test_failures_no_retry(self):
        for path in ['/redirect','/huge','/error','/bad']:
            with self.subTest(path=path):
                p=self.make(path=path); n=len(self.server.requests)
                with self.assertRaises(DiveError): p.ask('s','r')
                self.assertEqual(len(self.server.requests),n+1); self.assertEqual(p.usage.calls,1); self.assertEqual(p.usage.unknown_usage,1)
    def test_price_estimate(self):
        p=self.make(input_usd_per_million=2,output_usd_per_million=5); p.ask("s","r"); self.assertAlmostEqual(p.estimated_known_usd(),39/1_000_000)
    def test_unknown_usage(self):
        p=self.make(path='/no-usage'); p.ask('s','r'); self.assertEqual(p.usage.unknown_usage,1)
    def test_gemini_thinking_cost_counts_incomplete_response(self):
        provider = self.make('gemini', '/gemini/incomplete', gemini_thinking_level='minimal',
                             gemini_action_schema=True, gemini_media_resolution='low')
        with self.assertRaisesRegex(DiveError, 'Incomplete'):
            provider.ask('system', 'request', self.frame)
        body = json.loads(self.server.requests[-1][2])
        self.assertEqual(body['generationConfig']['thinkingConfig'], {'thinkingLevel':'minimal'})
        self.assertEqual(body['generationConfig']['mediaResolution'], 'MEDIA_RESOLUTION_LOW')
        self.assertEqual(body['generationConfig']['responseJsonSchema']['required'], ['message','action'])
        self.assertEqual((provider.usage.input_tokens, provider.usage.output_tokens), (12,17))
        self.assertEqual(provider.usage.unknown_usage, 0)

    def test_openrouter_cost_report_can_be_zero(self):
        provider = self.make()
        provider.usage.unknown_usage = 2
        provider.record_usage({'usage':{'prompt_tokens':1,'completion_tokens':2,'cost':0}}, 'openrouter.ai')
        provider.record_usage({'usage':{'prompt_tokens':1,'completion_tokens':2,'cost':0.002}}, 'openrouter.ai')
        self.assertEqual(provider.usage.cost_reports, 2)
        self.assertAlmostEqual(provider.usage.reported_cost_credits, 0.002)
    def test_workflow_schema_overrides_the_default_gemini_action_schema(self):
        from opendive.workflows import INTERPRET_SCHEMA
        provider = self.make('gemini', '/gemini/{model}', gemini_action_schema=True)
        provider.ask('system', 'request', json_schema=INTERPRET_SCHEMA)
        body = json.loads(self.server.requests[-1][2])
        self.assertEqual(body['generationConfig']['responseJsonSchema'], INTERPRET_SCHEMA)
        self.assertEqual(provider.usage.image_bytes, 0)
    def test_endpoint(self):
        for url in ['http://example.com/x','https://user:pass@example.com/x','https://example.com/x?key=secret','file:///tmp/x','https://example.com:bad/x']:
            with self.subTest(url=url),self.assertRaises(DiveError): Config('openai',url,'test')
    def test_whisper(self):
        b=io.BytesIO()
        with wave.open(b,'wb') as f: f.setnchannels(1); f.setsampwidth(2); f.setframerate(16000); f.writeframes(b'\0'*32000)
        self.assertEqual(transcribe(b.getvalue(),self.base+'/whisper'),'hello'); self.assertIn(b'voice.wav',self.server.requests[-1][2])
        with self.assertRaises(DiveError): transcribe(b.getvalue(),'https://example.com/whisper')
        with self.assertRaises(DiveError): transcribe(b'bad',self.base+'/whisper')
if __name__=='__main__': unittest.main()
