"""Independent offline executable state model. No actual desktop or provider calls."""
import base64,json
from pathlib import Path
from urllib.parse import quote
ROOT=Path(__file__).resolve().parent.parent
TOOL=json.loads((ROOT/'fixtures/desktop-tool.json').read_text(encoding='utf-8'))
INSTRUCTIONS=(ROOT/'fixtures/instructions.txt').read_text(encoding='utf-8').rstrip('\n')
class Model:
 def __init__(self,q,mutation=None):
  self.model=q['model'];self.mutation=mutation;self.g=0;self.closed=False;self.pending=False;self.queue=[];self.rounds=None;self.speaking=None;self.id=None;self.started=None;self.started_idx=None;self.opened=False;self.reply='';self.frames=[];self.acts=[];self.now=0;self.timer=None;self.preview=None;self.uploaded=None;self.effects=[];self.cont=None
  self.emit('connect',dict(url='wss://api.openai.com/v1/realtime?model='+quote(self.model,safe="~!*'()"),options=dict(headers={'Authorization':'Bearer fake-key'},perMessageDeflate=False,handshakeTimeout=10000)))
 def emit(self,kind,value=None):self.effects.append(dict(kind=kind,value=value))
 def snapshot(self):
  result=dict(effects=self.effects,state=dict(generation=self.g,closed=self.closed,pending=self.pending,queued=len(self.queue),rounds=self.rounds,speaking=self.speaking,id=self.id,started=self.started));self.effects=[];return result
 def send(self,type,**kw):
  if self.closed:return
  m=dict(type=type,**kw)
  if self.opened:self.emit('send',m)
  elif len(self.queue)<500:self.queue.append(m)
  else:self.fail('Connection timed out.')
 def stop(self):self.speaking=self.preview=self.uploaded=self.timer=None
 def close(self):self.closed=True;self.g+=1;self.stop();self.opened=False;self.emit('socket_close')
 def fail(self,error):
  if not self.closed:self.close();self.emit('error',error)
 def interrupt(self):
  self.g+=1;self.stop()
  if self.pending:self.send('response.cancel');self.pending=False
  self.emit('cancel')
 def capture(self,prefetch=False,text=None):
  if not prefetch:self.emit('arm');self.emit('status','Looking…')
  self.emit('frame',{'id':len(self.frames)});self.frames.append((self.g,prefetch,text,self.now))
 def request(self):
  self.id=self.started=self.started_idx=None;self.pending=True;self.reply='';self.send('response.create',response={'metadata':{'turn':str(self.g)}});self.emit('status','Thinking…')
 def image(self,value,text=None):
  content=[dict(type='input_image',image_url=value)]
  if text:content.append(dict(type='input_text',text=text))
  self.send('conversation.item.create',item=dict(type='message',role='user',content=content))
 def frame(self,e):
  g,pre,text,at=self.frames[e['id']];value=e.get('value');error=e.get('error')
  if pre:
   if self.speaking!=g:return
   if error:self.fail(error);return
   if not value:return
   self.preview=(value,at)
   if not self.uploaded:self.uploaded=value;self.image(value)
   self.timer=self.now+350
  else:
   if error:self.fail(error);return
   if self.closed or (g!=self.g and self.mutation!='stale-frame'):return
   self.image(value,text);self.request()
 def start_act(self,call):
  if call.get('name')!='desktop':self.fail('Unknown tool');return None
  try:steps=json.loads(call['arguments'])['steps']
  except (ValueError,KeyError):self.fail('Invalid tool arguments');return None
  # Test domain: wait/label and empty/unsupported calls. Full validation is in Rust commands::validate.
  if not isinstance(steps,list) or not 1<=len(steps)<=8:self.fail('Expected 1–8 actions');return None
  i=len(self.acts);self.acts.append([self.g,call['call_id'],False]);self.emit('act',dict(id=i,steps=steps));return i
 def continue_calls(self):
  if self.cont is None:return
  g,calls,waiting=self.cont
  if self.closed or g!=self.g:self.cont=None;return
  if waiting is not None and not self.acts[waiting][2]:return
  while calls:
   call=calls.pop(0)
   if call.get('call_id')==self.started and self.started_idx is not None and self.mutation!='duplicate-act':i=self.started_idx
   else:i=self.start_act(call)
   if i is None:self.cont=None;return
   if not self.acts[i][2]:self.cont=(g,calls,i);return
  self.cont=None;self.capture()
 def act(self,e):
  g,cid,_=self.acts[e['id']];self.acts[e['id']][2]=True
  if not self.closed and (g==self.g or self.mutation=='stale-act'):
   if e.get('error'):self.fail(e['error'])
   else:self.send('conversation.item.create',item=dict(type='function_call_output',call_id=cid,output=e.get('value') or 'Executed'))
  self.continue_calls()
 def message(self,e):
  if self.closed:return
  t=e['type'];r=e.get('response',{});current=r.get('metadata',{}).get('turn')==str(self.g)
  if t=='error':
   if e['error']['code']!='response_cancel_not_active':self.fail(e['error']['message'])
  elif t=='input_audio_buffer.speech_started':self.interrupt();self.emit('status','Listening…');self.speaking=self.g;self.capture(True)
  elif t=='input_audio_buffer.committed':
   if self.speaking!=self.g:return
   self.rounds=0
   if self.preview and self.now-self.preview[1]<(500 if self.mutation!='preview-boundary' else 501):
    if self.preview[0]!=self.uploaded:self.image(self.preview[0])
    self.stop();self.emit('arm');self.request()
   else:self.stop();self.capture()
  elif t=='response.created':
   if current:self.id=r['id']
  elif t=='response.output_text.delta':
   if self.pending and self.id==e['response_id']:self.reply+=e['delta'];self.emit('status',self.reply)
  elif t=='response.output_item.done':
   c=e['item']
   if self.pending and self.id and self.id==e['response_id'] and not self.started and c.get('type')=='function_call' and c.get('status')=='completed' and c.get('call_id') and (self.rounds or 0)<20:
    self.started=c['call_id'];self.started_idx=self.start_act(c)
  elif t=='response.done':
   if not current or not self.pending:return
   self.pending=False
   if r['status']!='completed':self.fail(r.get('status_details',{}).get('error',{}).get('message') or 'Response interrupted.');return
   calls=[c for c in r['output'] if c.get('type')=='function_call']
   if not calls:self.emit('done',self.reply or 'Done');return
   self.rounds=(self.rounds or 0)+1
   if self.rounds>(20 if self.mutation!='round-cap' else 21):self.fail('Paused after 20 steps. Ask to continue.');return
   self.cont=(self.g,calls,None);self.continue_calls()
 def step(self,e):
  k=e['kind']
  if k=='open':
   self.opened=True;session=dict(type='realtime',output_modalities=['text'],instructions=INSTRUCTIONS+'\nUser preferences: simulation',tools=[TOOL],audio={'input':{'format':{'type':'audio/pcm','rate':24000},'turn_detection':{'type':'server_vad','silence_duration_ms':270,'prefix_padding_ms':300,'create_response':False,'interrupt_response':False}}})
   if self.model in ['gpt-realtime-2.1','gpt-realtime-2.1-mini']:session['reasoning']={'effort':'low'}
   self.send('session.update',session=session)
   for m in self.queue:self.emit('send',m)
   self.queue=[]
  elif k=='ask':self.interrupt();self.rounds=0;self.capture(text=e.get('text'))
  elif k=='interrupt':self.interrupt()
  elif k=='close':self.close()
  elif k=='socket_error':self.fail(e['error'])
  elif k=='socket_closed':self.fail('Disconnected. Try again.')
  elif k=='audio':self.send('input_audio_buffer.append',audio=base64.b64encode(bytes(e['bytes'])).decode())
  elif k=='message':self.message(e['data'])
  elif k=='frame':self.frame(e)
  elif k=='act':self.act(e)
  elif k=='advance':
   target=self.now+e['ms']
   if self.timer is not None and self.timer<=target:self.now=self.timer;self.timer=None;self.capture(True)
   self.now=target
  else:raise ValueError(k)
 def run(self,events):
  snapshots=[self.snapshot()]
  for e in events:self.step(e);snapshots.append(self.snapshot())
  return snapshots
