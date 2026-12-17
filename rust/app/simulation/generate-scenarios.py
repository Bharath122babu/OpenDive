"""Deterministic scenario construction. No provider, desktop or network access."""
import json, random
from pathlib import Path
out=[]
def E(kind,**kw): return dict(kind=kind,**kw)
def msg(type,**kw): return E('message',data=dict(type=type,**kw))
def ask(text='Describe this screen'): return E('ask',text=text)
def frame(i,value='mock:image',**kw): return E('frame',id=i,value=value,**kw)
def act(i,value='mock result',**kw): return E('act',id=i,value=value,**kw)
def created(g=1,id='r1'): return msg('response.created',response={'id':id,'metadata':{'turn':str(g)}})
def delta(text='Hello',id='r1'): return msg('response.output_text.delta',response_id=id,delta=text)
def call(id='c1',steps=None,name='desktop',status='completed'):
 return dict(type='function_call',call_id=id,name=name,status=status,arguments=json.dumps({'steps':steps if steps is not None else [{'action':'label','x':500,'y':500,'text':'Example'}]},separators=(',',':')))
def item(c,id='r1'): return msg('response.output_item.done',response_id=id,item=c)
def done(g=1,calls=(),status='completed',**kw):return msg('response.done',response=dict(metadata={'turn':str(g)},status=status,output=list(calls),**kw))
def start():return [E('open'),ask(),frame(0),created()]
def add(name,ev,model='gpt-realtime-2.1'):out.append(dict(name=name,model=model,events=ev))
add('text success',start()+[delta('Hello '),delta('world'),done()]);add('queue before connect',[ask(),frame(0),E('audio',bytes=[0,255,4]),E('open'),created(),delta(),done()]);add('alternate model setup',[E('open')],'custom-model')
add('socket failure',[E('socket_error',error='offline'),E('socket_closed'),E('audio',bytes=[0])]);add('queue overflow',[E('audio',bytes=[1])]*501);add('close while capturing', [E('open'),ask(),E('close'),frame(0),delta(),done()]);add('frame rejection',[E('open'),ask(),frame(0,error='capture failed')]);add('stale frame',[E('open'),ask(),ask('new turn'),frame(0),frame(1),created(2,'r2'),delta('stale'),delta('new','r2'),done(1),done(2)]);
add('cancel while pending',start()+[E('interrupt'),delta(),done()]);add('ignorable server error',start()+[msg('error',error={'code':'response_cancel_not_active','message':'ignored'}),delta(),done()]);add('fatal server error',start()+[msg('error',error={'code':'other','message':'provider error'})]);add('failed response',start()+[done(status='failed')]);add('failed response detail',start()+[done(status='failed',status_details={'error':{'message':'specific failure'}})]);add('default answer',start()+[done()]);
c1,c2=call(),call('c2',[{'action':'wait'}]);
add('early tool completes before done',start()+[item(c1),act(0),done(calls=[c1]),frame(1),created(1,'r2'),delta('result','r2'),done()]);add('early tool completes after done',start()+[item(c1),done(calls=[c1]),act(0),frame(1),done()]);add('serial two tools',start()+[item(c1),item(c2),done(calls=[c1,c2]),act(0),act(1),frame(1),done()]);add('two tools without early event',start()+[done(calls=[c1,c2]),act(0),act(1),frame(1),done()]);add('wrong response id',start()+[item(c1,'old'),item(c1),done(calls=[c1]),act(0),frame(1),done()]);add('incomplete tool',start()+[item(call(status='in_progress')),done(calls=[c1]),act(0),frame(1),done()]);add('invalid tool',start()+[item(call(name='unknown'))]);add('invalid steps',start()+[done(calls=[call(steps=[])])]);add('action rejection',start()+[item(c1),act(0,error='user took over')]);add('stale action',start()+[item(c1),done(calls=[c1]),ask('new'),act(0),frame(1),created(2,'r2'),delta('fresh','r2'),done(2)]);add('stale action rejection',start()+[item(c1),ask('new'),act(0,error='cancelled'),frame(1),done(2)]);add('empty result fallback',start()+[item(c1),act(0,value=''),done(calls=[c1]),frame(1),done()]);
# Audio preview: original uploads opening and fresh final frames, never every preview.
speech=msg('input_audio_buffer.speech_started');commit=msg('input_audio_buffer.committed');advance=lambda n:E('advance',ms=n)
add('speech fresh preview',[E('open'),speech,frame(0,'first'),advance(350),frame(1,'last'),commit,created(),delta(),done()]);add('speech stale preview',[E('open'),speech,frame(0,'first'),advance(500),commit,frame(1,'stale'),frame(2,'fresh'),created(),done()]);add('speech before frame',[E('open'),speech,commit,frame(0),frame(1),done()]);add('speech duplicate commit',[E('open'),speech,frame(0),commit,commit,done()]);add('speech frame failure',[E('open'),speech,frame(0,error='capture failed')]);add('speech cancelled frame failure',[E('open'),speech,E('interrupt'),frame(0,error='old capture failed')]);add('speech no frame',[E('open'),speech,frame(0,value=''),commit,frame(1),done()]);add('commit without speech',[E('open'),commit]);add('speech same frame',[E('open'),speech,frame(0),advance(350),frame(1),commit,done()]);
# Extra boundary and race probes: preserve even surprising source behavior.
add('stale typed frame rejection closes newer turn',[E('open'),ask('old'),ask('new'),frame(0,error='old capture failed'),frame(1)])
add('speech fresh at 499ms',[E('open'),speech,frame(0,'first'),advance(349),advance(150),commit,done()])
add('speech stale at exactly 500ms',[E('open'),speech,frame(0,'first'),advance(500),commit,frame(1,'old'),frame(2,'new'),done()])
add('speech late capture timestamp',[E('open'),speech,advance(501),frame(0,'first'),commit,frame(1,'new'),done()])
add('queue exact 500 then open',[E('audio',bytes=[0,1])]*500+[E('open')])
add('close callback during active turn',start()+[E('socket_closed'),delta('late'),done()])
add('response text stale generation',start()+[ask('new'),frame(1),created(1,'r1'),delta('old','r1'),created(2,'r2'),delta('new','r2'),done(2)])
add('url model encoding',[E('open')],'a/b +한글')
ev=start()
for i in range(21):
 ev += [done(calls=[c1])]
 if i<20:ev += [act(i),frame(i+1),created(1,f'r{i+2}')]
add('20 round cap',ev)
# Seeded variations change schedules, text, and transport opening; they are
# reproducible and independent of the oracle outputs.
r=random.Random(20261215)
for i in range(180):
 text=r.choice(['hello','한글','नमस्ते','emoji 🌟','', 'a'*128]); g=1; ev=[ask(text)]
 if r.randrange(2):ev.insert(0,E('open'))
 ev+=[frame(0,f'mock:{i}')]
 if not any(x['kind']=='open' for x in ev):ev+=[E('open')]
 ev+=[created()]
 if i%6==0:ev += [item(c1),done(calls=[c1]),act(0),frame(1),done()]
 elif i%6==1:ev += [delta(text),E('interrupt'),done()]
 elif i%6==2:ev += [created(0,'old'),delta('ignored','old'),delta(text),done()]
 elif i%6==3:ev += [E('audio',bytes=[r.randrange(256) for _ in range(8)]),delta(text),done()]
 elif i%6==4:ev += [item(c1),act(0),done(calls=[c1]),frame(1),done()]
 else:ev += [done(status='failed')]
 add(f'seeded-{i:03d}',ev,r.choice(['gpt-realtime-2.1','gpt-realtime-2.1-mini','other']))
Path(__file__).with_name('scenarios.json').write_text(json.dumps(out,ensure_ascii=False,separators=(',',':'))+'\n')
print(len(out),'scenarios')
