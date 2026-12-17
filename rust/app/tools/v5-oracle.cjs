// Golden observations of the supplied original JS, without native actions or network.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),Module=require('node:module'),assert=require('node:assert/strict');
const root=path.resolve(process.argv[2]||'.');
const load=Module._load;Module._load=function(id,...args){if(id==='ws')return class{constructor(){throw Error('Network forbidden');}};return load.call(this,id,...args);};
let MiniCPM;try{MiniCPM=require(path.join(root,'app/minicpm.js'));}finally{Module._load=load;}
const src=fs.readFileSync(path.join(root,'app/label-worker.js'),'utf8');
const mask=vm.runInNewContext('('+src.slice(src.indexOf('function mask('),src.indexOf('async function locate()')).trim()+')');
const flush=async()=>{for(let i=0;i<30;i++)await Promise.resolve();};
const jpeg='data:image/jpeg;base64,YWJj';
const msg=(type,rest={})=>({kind:'message',data:{type,...rest}});
const connected=[{kind:'open'},msg('session.created',{mode:'full_duplex'})];
const audio=(count,sample=0,buffered=0)=>({kind:'audio',count,sample,buffered});
const frame=(id=0,value=jpeg)=>({kind:'frame',id,value});
const scenarios=[
 ['init and text',[...connected,{kind:'ask'},{kind:'interrupt'},{kind:'close'}]],
 ['silence',[...connected,audio(49),audio(1),frame(),{kind:'close'}]],
 ['negative pcm',[...connected,audio(25,-32768),audio(25,32767),frame(),{kind:'close'}]],
 ['caption only',[...connected,msg('response.output.delta',{response_id:'a',text:'{"action":"click"}'}),msg('response.done',{response_id:'a',text:'ignored'}),msg('response.done',{response_id:'b',text:' next'}),msg('response.output.delta',{kind:'listen'}),msg('response.done',{response_id:'c',text:' final '}),{kind:'close'}]],
 ['close pending',[...connected,audio(50),{kind:'close'},frame(),msg('response.done',{text:'late'})]],
 ['invalid frame',[...connected,audio(50),frame(0,'data:image/png;base64,YWJj')]],
 ['capture error',[...connected,audio(50),{kind:'frame',id:0,error:'capture failed'}]],
 ['capture behind',[...connected,audio(50),audio(50),frame()]],
 ['backlog above limit',[...connected,audio(50,0,524289)]],
 ['backlog boundary',[...connected,audio(50,0,524288),frame(),{kind:'close'}]],
 ['invalid block',[...connected,{kind:'audio',count:100,size:639},audio(50),frame(),{kind:'close'}]],
 ['malformed event',[...connected,{kind:'raw',data:'{bad'}]],
 ['server error',[...connected,msg('error')]],
 ['socket error',[...connected,{kind:'socket_error'}]],
 ['socket closed',[...connected,{kind:'socket_closed'}]],
 ['wrong handshake',[{kind:'open'},msg('session.created',{mode:'other'})]],
 ['timeout',[{kind:'open'},{kind:'timeout'}]],
 ['missed cap',[...connected,...Array.from({length:10},(_,i)=>[audio(50),frame(i)]).flat(),audio(50)]],
 ['long caption',[...connected,msg('response.output.delta',{text:'x'.repeat(2999)}),msg('response.output.delta',{text:'abc'}),{kind:'close'}]],
 ['caption resets missed',[...connected,...Array.from({length:10},(_,i)=>[audio(50),frame(i)]).flat(),msg('response.done',{text:'ok'}),audio(50),frame(10),{kind:'close'}]],
];
async function trace(events){let effects=[],snapshots=[],frames=[],timer;const emit=(kind,value=null)=>effects.push({kind,value});
 const saved=[global.setTimeout,global.clearTimeout];global.setTimeout=fn=>{timer=fn;return 1;};global.clearTimeout=()=>{timer=undefined;};
 class Socket{constructor(){this.handlers={};this.bufferedAmount=0;}on(name,fn){this.handlers[name]=fn;}send(raw){emit('send',JSON.parse(raw));}close(){emit('close');this.handlers.close?.();}emit(name,v){this.handlers[name]?.(v);}}
 const client=new MiniCPM(null,{done:s=>emit('done',s),cancel:()=>emit('cancel'),error:s=>emit('error',s),frame:background=>new Promise((resolve,reject)=>{emit('capture',{id:frames.length,background});frames.push({resolve,reject});})},Socket,async()=>({ok:true,json:async()=>({status:'ok',engine:'comni',opensky_local:true})}));
 let ready;try{
 ready=client.voiceReady().then(()=>{if(client.connected)emit('ready');},e=>emit('error',e.message));await flush();
 for(const e of events){switch(e.kind){
 case 'open':client.ws.emit('open');break;
 case 'message':client.ws.emit('message',JSON.stringify(e.data));break;
 case 'raw':client.ws.emit('message',e.data);break;
 case 'audio':{client.ws.bufferedAmount=e.buffered||0;const b=Buffer.alloc(e.size||640);if(!e.size)for(let i=0;i<320;i++)b.writeInt16LE(e.sample||0,i*2);for(let i=0;i<e.count;i++)client.audio(b);break;}
 case 'frame':{const f=frames[e.id];assert(f);e.error?f.reject(Error(e.error)):f.resolve(e.value);break;}
 case 'ask':await client.ask();break;
 case 'interrupt':client.interrupt();break;
 case 'close':client.close();break;
 case 'timeout':timer?.();break;
 case 'socket_error':client.ws.emit('error');break;
 case 'socket_closed':client.ws.emit('close');break;
 default:throw Error(e.kind);
 }await flush();snapshots.push(effects);effects=[];}return snapshots;
 }finally{if(!client.controller.signal.aborted)client.close();await ready;[global.setTimeout,global.clearTimeout]=saved;}}
function masks(){let seed=987654321;const rnd=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed>>>24;};const cases=[];
 for(const [w,h] of [[1,1],[2,3],[16,16],[17,17],[33,2],[32,32],[37,29],[65,40]])for(const type of ['random','dark','white','checker','bright-label']){
 const data=Uint8Array.from({length:w*h*4},(_,i)=>{if(i%4===3)return rnd();let p=i>>2,x=p%w,y=Math.floor(p/w);return type==='random'?rnd():type==='dark'?20:type==='white'?255:type==='checker'?((x+y)%2?255:20):((x>=w/3&&x<2*w/3&&y>=h/3&&y<2*h/3)?255:20);});const input=Array.from(data);mask({data,width:w,height:h});cases.push({width:w,height:h,input,expected:Array.from(data)});}
 return cases;}
(async()=>{const rows=[];for(const [name,events] of scenarios)rows.push({name,events,expected:await trace(events)});const ms=masks();const dir=path.join(__dirname,'../fixtures');for(const [file,data] of [['minicpm-v5.json',rows],['ocr-mask-v5.json',ms]]){const p=path.join(dir,file),out=JSON.stringify(data)+'\n';if(process.argv.includes('--verify'))assert.equal(fs.readFileSync(p,'utf8'),out);else fs.writeFileSync(p,out);}console.log(`${rows.length} MiniCPM scenarios, ${rows.reduce((a,r)=>a+r.events.length,0)} event snapshots; ${ms.length} OCR bitmaps from original. Rust not executed.`);})().catch(e=>{console.error(e);process.exitCode=1;});
