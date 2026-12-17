// Record the original Live class, with no external I/O. All asynchronous
// completions and timer firings are controlled by the scenario, not wall time.
const fs=require('node:fs'),path=require('node:path'),Module=require('node:module'),assert=require('node:assert/strict');
const root=path.resolve(process.env.OPENSKY_ORIGINAL||process.argv[2]||'.');
const load=Module._load; Module._load=function(id,...args){if(id==='ws')return class{constructor(){throw Error('Network forbidden');}};return load.call(this,id,...args);};
let Live;try{Live=require(path.join(root,'app/realtime.js'));}finally{Module._load=load;}
const flush=async()=>{for(let i=0;i<40;i++)await Promise.resolve();};
async function trace(q){
 let now=0,timers=new Map(),nextTimer=0,frames=[],acts=[],effects=[],trace=[]; const add=(kind,value=null)=>effects.push({kind,value});
 const saved=[Date.now,global.setTimeout,global.clearTimeout];
 Date.now=()=>now;global.setTimeout=(fn,delay)=>{const id=++nextTimer;timers.set(id,{fn,at:now+delay});return id;};global.clearTimeout=id=>timers.delete(id);
 class Socket{constructor(url,opts){this.readyState=0;this.handlers={};add('connect',{url,options:opts});}on(name,fn){this.handlers[name]=fn;}send(raw){add('send',JSON.parse(raw));}close(){this.readyState=3;add('socket_close');}emit(name,v){this.handlers[name]?.(v);}}
 const deferred=(list,kind,value)=>new Promise((resolve,reject)=>{const id=list.length;list.push({resolve,reject,done:false});add(kind,{id,...value});});
 const client=new Live('fake-key',{model:q.model,preferences:'simulation',arm:()=>add('arm'),status:v=>add('status',v),frame:()=>deferred(frames,'frame',{}),act:steps=>deferred(acts,'act',{steps}),cancel:()=>add('cancel'),done:v=>add('done',v),error:v=>add('error',v)},Socket);
 const state=()=>({generation:client.generation,closed:!!client.closed,pending:!!client.pending,queued:client.queue.length,rounds:client.rounds??null,speaking:client.speaking??null,id:client.id??null,started:client.started?.id??null});
 const snapshot=()=>{trace.push({effects,state:state()});effects=[];};
 try{snapshot();for(const e of q.events){switch(e.kind){
 case 'open':client.ws.readyState=1;client.ws.emit('open');break;
 case 'ask':client.ask(e.text).catch(err=>client.fail(err.message));break;
 case 'interrupt':client.interrupt();break;
 case 'close':client.close();break;
 case 'socket_error':client.ws.emit('error',Error(e.error));break;
 case 'socket_closed':client.ws.emit('close');break;
 case 'audio':client.audio(Buffer.from(e.bytes));break;
 case 'message':client.ws.emit('message',JSON.stringify(e.data));break;
 case 'frame':case 'act':{const item=(e.kind==='frame'?frames:acts)[e.id];assert(item&&!item.done,`Bad completion ${JSON.stringify(e)}`);item.done=true;if(e.error)item.reject(Error(e.error));else item.resolve(e.value);break;}
 case 'advance':{const target=now+e.ms;let steps=0;while(true){const ready=[...timers.entries()].filter(([,t])=>t.at<=target).sort((a,b)=>a[1].at-b[1].at||a[0]-b[0])[0];if(!ready)break;if(++steps>1000)throw Error('Timer runaway');timers.delete(ready[0]);now=ready[1].at;ready[1].fn();await flush();}now=target;break;}
 default:throw Error('Unknown simulation event '+e.kind);
 }await flush();snapshot();}return trace;}finally{[Date.now,global.setTimeout,global.clearTimeout]=saved;}
}
module.exports={trace};
if(require.main===module)(async()=>{const scenarios=JSON.parse(fs.readFileSync(path.join(__dirname,'../simulation/scenarios.json')));const out=path.join(__dirname,'../fixtures/realtime-simulation.jsonl');let transitions=0;const lines=[];for(const q of scenarios){const expected={ok:await trace(q)};transitions+=expected.ok.length;lines.push(JSON.stringify({query:{op:'realtime_sim',...q},expected}));}fs.writeFileSync(out,lines.join('\n')+'\n');console.log(`${lines.length} scenarios, ${transitions} snapshots recorded from original Live class`);})().catch(e=>{console.error(e);process.exitCode=1;});
