// Run only against the original checkout. This oracle never performs live I/O.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),Module=require('node:module');
const source=path.resolve(process.env.OPENSKY_ORIGINAL || (require.main===module ? process.argv[2]||'../../..' : path.join(__dirname,'..')));
const out=path.resolve(process.argv[3]||path.join(__dirname,'../fixtures'));
const load=n=>require(path.join(source,'app',n));
const commands=load('commands'),languages=load('languages'),local=load('local-services'),providers=load('providers'),pointing=load('pointing'),speech=load('speech'),guard=load('input-guard'),updates=load('updates'),linux=load('linux'),{Visibility}=load('visibility');
// gemini-wire imports the realtime module only for a constant prompt. Fail if
// any code attempts to instantiate a WebSocket. No simulated network results.
const oldLoad=Module._load;Module._load=function(id,...a){if(id==='ws')return class{constructor(){throw Error('Network forbidden in oracle');}};return oldLoad.call(this,id,...a)};
let wire;try{wire=load('gemini-wire');}finally{Module._load=oldLoad;}
function dispatch(q){switch(q.op){
case 'language_code':return languages.languageCode(q.input);
case 'whisper_language':return languages.whisperLanguage(q.input);
case 'language_instructions':return languages.languageInstructions(q.input);
case 'language_catalog':return languages.languageCatalog();
case 'endpoint':return local.endpoint(q.name,q.env);
case 'local_model':return local.localModel(q.input);
case 'studio_id':return local.studioId(q.input);
case 'chord':return linux.chord(q.input);
case 'match_label':return pointing.matchLabel(q.words,q.target,q.width,q.height);
case 'wave':return speech.wave(Buffer.from(q.bytes),q.rate);
case 'is_loud':return speech.isLoud(Buffer.from(q.bytes));
case 'find_update':return updates.findUpdate(q.releases,q.current,q.platform,q.arch);
case 'verify_manifest':return updates.verifyManifest(q.info,q.target);
case 'available_key':return providers.availableKey(q.config,q.env);
case 'model_settings':return providers.modelSettings(q.config,q.env);
case 'credentials':return providers.credentials(q.config,q.env);
case 'codex_models':return providers.codexModels(q.data);
case 'pointer_mode':return guard.pointerMode(q.mode,q.platform);
case 'moved':return guard.movedDuringAction(q.mode,q.expected,q.current);
case 'watch':{const f=guard.watchMovement(q.mode);return q.samples.map(p=>f(p,p.now));}
case 'windows_typing':return guard.windowsTyping(v=>q.held.includes(v)?-32768:0);
case 'align':{const moves=[];let i=0,error=null;const screen={dipToScreenPoint:p=>({x:p.x*2,y:p.y*2}),getCursorScreenPoint:()=>q.observed[i++]??q.target};try{guard.alignWindowsPointer(q.target,q.current,screen,p=>moves.push(p),q.mode);}catch(e){error=e.message;}return {moves,error};}
case 'visibility':{let {visible,focused,bounds}=q,destroyed=false;const events=[];const v=new Visibility({isVisible:()=>visible,isFocused:()=>focused,isDestroyed:()=>destroyed,getBounds:()=>bounds,hide:()=>{visible=false;events.push('hide');},showInactive:()=>{visible=true;events.push('showInactive');}});for(const a of q.actions){switch(a.kind){case 'park':events.push(v.park(a.point));break;case 'restore':v.restore();break;case 'visible':visible=a.value;break;case 'focused':focused=a.value;break;case 'destroyed':destroyed=a.value;break;}}return {events,visible};}
case 'context':{let now=0;const c=new commands.LocalCommands(()=>now),results=[];for(const a of q.actions){now=a.now;if(a.kind==='match')results.push(c.match(a.input,a.language)??null);else if(a.kind==='completed')c.completed(a.step);else c.reset();}return results;}
case 'pcm':{let P,blocks=[];vm.runInNewContext(fs.readFileSync(path.join(source,'app/audio.js'),'utf8'),{sampleRate:q.rate,AudioWorkletProcessor:class{constructor(){this.port={postMessage:b=>blocks.push(Array.from(new Uint8Array(b)))}}},registerProcessor:(_,c)=>P=c});const p=new P();for(const b of q.blocks)p.process([[Float32Array.from(b)]]);return blocks;}
case 'speech':{const events=[],ids=new Map();let token=0;const sp=new speech.Speech(()=>events.push({event:'start'}),(audio,pending)=>events.push({event:'submit',length:audio.length,pending:pending?ids.get(pending.controller.signal):null}),()=>events.push({event:'prepare'}),q.rate);if(q.local)sp.useLocalTranscription((audio,signal)=>{const id=++token;ids.set(signal,id);events.push({event:'recognize',token:id,length:audio.length});signal.addEventListener('abort',()=>events.push({event:'cancel',token:id}));return Promise.resolve('');});for(const b of q.blocks){const block=Buffer.alloc(q.rate/25);for(let i=0;i<block.length;i+=2)block.writeInt16LE(b.sample,i);for(let i=0;i<b.count;i++)sp.push(block);}return events;}
case 'wire':{const w=wire[q.provider](q.key??'synthetic-test-key',q.model??'synthetic-model',q.preferences??'');switch(q.method){case 'connection':{const {url,headers,rate}=w;return {url,headers,rate};}case 'setup':return w.setup(q.handle);case 'audio':return w.audio(q.data);case 'image':return w.image(q.data);case 'text':return w.text(q.text,q.data);case 'read':return w.read(q.message);case 'results':{const calls=structuredClone(q.calls);return {messages:w.results(calls,q.data,q.finished),calls};}}}
case 'local':return commands.local(q.input,q.language,q.platform);
case 'validate':return commands.validate(q.steps);
case 'gateway':return load('gateway-url').normalizeBaseUrl(q.input);
default:throw Error('Unknown operation');}}
function record(q){try{return {query:q,expected:{ok:dispatch(q)??null}};}catch(e){return {query:q,expected:{error:e.message}};}}
function save(name,cases){const a=cases.map(q=>JSON.stringify(record(q))).join('\n')+'\n';const b=cases.map(q=>JSON.stringify(record(q))).join('\n')+'\n';if(a!==b)throw Error('Oracle unstable: '+name);fs.mkdirSync(out,{recursive:true});fs.writeFileSync(path.join(out,name),a);console.log(`${name}: ${cases.length} stable cases (two independent evaluations per input)`);}
module.exports={dispatch,record};
if(require.main===module){
const cases=[];const add=(op,rest={})=>cases.push({op,...rest});
for(const input of [...languages.languageCatalog().map(r=>r.id),'auto','unknown','tl','jw','no','EN','zh-TW',null,1,[]])for(const op of ['language_code','whisper_language','language_instructions'])add(op,{input});add('language_catalog');
for(const name of ['studio','whisper','minicpm','ollama','constructor','unknown']){add('endpoint',{name,env:{}});for(const port of ['1','65535','65536','0','01','-2','abc','80/path',' 80',''])add('endpoint',{name,env:{['OPENSKY_'+name.toUpperCase()+'_PORT']:port}});}
for(const input of ['qwen3-vl:2b-instruct','cloud','Qwen-CLOUD','a/cloud:b','cloudy','a/cloudy','x'.repeat(160),'x'.repeat(161),'A/Model:1','模型 4','😀','a b','a+b','_a','-a','a\n','a\t',null,42,{},[]])for(const op of ['local_model','studio_id'])add(op,{input});
for(const input of ['primary+a','ctrl+shift+tab','META + Alt + Return','ctrl+enter','ctrl+shift+meta+alt+z','a','-','=','.',',','/','pageup','return','[','primary+','ctrl++x','ctrl+ctrl+ctrl+ctrl+ctrl+x','Primary + Space','é','1'])add('chord',{input});
const word=(text,left,right,confidence=.95,flags=2,top=20,bottom=40)=>({text,confidence,flags,rect:{left,right,top,bottom}});
const words=[word('Save',10,40),word('Open',70,100),word('New',10,20,.95,0),word('Tab',25,50)];
for(const target of ['Save','the save button','open link','new tab','new','S','保存','open!','save tab'])add('match_label',{words,target,width:200,height:100});
for(const w of [[word('Save',10,40,.779)],[word('Save',10,40,.78)],[word('Save',10,40),word('Save',100,140)],[word('II',0,5,.4,0),word('Save',10,40)],[word('II',0,5,.8,0),word('Save',10,40)],[word('Save',10,40,.95,0)],[word('Save',-40,-10)]])add('match_label',{words:w,target:'save',width:200,height:100});
for(const rate of [16000,24000,44100,48000])for(const bytes of [[],[0,0],[124,1],[125,1],[123,1],[255,127],[0,128],[0,0,255,127]])add('wave',{rate,bytes});
for(const samples of [[],[0],[379],[380],[381],[-380],[-381],[32767],[-32768],[0,380],[0,600]]){const b=Buffer.alloc(samples.length*2);samples.forEach((v,i)=>b.writeInt16LE(v,i*2));add('is_loud',{bytes:[...b]});}
const asset=(name,state='uploaded')=>({name,state});const release=(v,assets,more={})=>({tag_name:'v'+v,assets,...more});
const releases=[release('0.6.5',[asset('Opensky-0.6.5-win-x64-Setup.exe'),asset('latest.yml')]),release('0.7.0',[asset('Opensky-0.7.0-linux-x64.tar.gz')]),release('0.8.0',[asset('Opensky-0.8.0-mac-arm64.zip'),asset('latest-mac.yml')],{prerelease:true}),release('0.7.1',[asset('Opensky-0.7.1-mac-arm64.dmg')]),release('0.9.0',[asset('Opensky-0.9.0-linux-x64.AppImage','new')]),release('01.0.0',[])];
for(const platform of ['win32','darwin','linux','freebsd'])for(const arch of ['x64','arm64'])for(const current of ['0.6.3','0.7.0','0.7.1','invalid'])add('find_update',{releases,current,platform,arch});
const target={version:'1.0.0',file:'Opensky-1.0.0-mac-arm64.zip'},hash='A'.repeat(86)+'==';for(const files of [[],[{url:target.file,sha512:hash}],[{url:target.file,sha512:'bad'}],[{url:target.file,sha512:hash},{url:target.file.replace('.zip','.dmg'),sha512:hash}],[{url:target.file,sha512:hash},{url:'https://untrusted.example/x',sha512:hash}]])for(const version of ['1.0.0','1.0.1'])add('verify_manifest',{target,info:{version,files}});
for(const config of [{},{secret:'synthetic'},{geminiSecret:'synthetic',secret:'synthetic'},{model:'custom-local',models:{api:'override'}},{customBaseUrl:'https://test.example/v1',customSecret:'synthetic'}])for(const env of [{},{OPENAI_API_KEY:'synthetic',OPENSKY_MODEL:'override-env'},{GEMINI_API_KEY:'synthetic',OPENROUTER_API_KEY:'synthetic'},{OPENSKY_CUSTOM_API_KEY:'synthetic',OPENSKY_CUSTOM_BASE_URL:'https://test.example/v1/chat/completions'},{OPENSKY_CUSTOM_API_KEY:'synthetic',OPENSKY_CUSTOM_BASE_URL:'https://other.example/v1'}])for(const op of ['available_key','model_settings','credentials'])add(op,{config,env});
add('codex_models',{data:[{model:'a',inputModalities:['image']},{model:'b',inputModalities:['image','audio'],isDefault:true,serviceTiers:[{id:'priority',name:'Priority'},{id:'normal',name:'Normal'}]},{model:'c',inputModalities:['audio']},{model:'d',inputModalities:['image'],hidden:true},{model:'e',inputModalities:['image','audio']}]});
for(const platform of ['linux','win32','darwin'])for(const mode of ['sensitive','standard','controller','off','constructor','',null,999,['controller']])add('pointer_mode',{platform,mode});
for(const mode of ['sensitive','standard','controller']){for(let x=0;x<=18;x++)for(const y of [0,1])add('moved',{mode,expected:{x:0,y:0},current:{x,y}});for(const samples of [Array.from({length:67},(_,x)=>({x,y:0,now:x*45})),[0,8,16,24].map((x,i)=>({x,y:0,now:i*45})),[{x:0,y:0,now:0},{x:16,y:0,now:10000},{x:20,y:0,now:10045}]])add('watch',{mode,samples});}
for(const held of [[],[195],[218],[219],[195,65],[7],[222],[223],Array.from({length:24},(_,i)=>195+i)])add('windows_typing',{held});
for(const [mode,offset,final] of [['controller',1,0],['controller',16,1],['controller',17,0],['standard',10,0],['standard',11,0],['sensitive',6,0],[null,1,0]])add('align',{mode,target:{x:-500,y:300},current:{x:-499,y:300},observed:[{x:-500+offset,y:300},{x:-500+final,y:300}]});
for(const visible of [true,false])for(const focused of [true,false])for(const point of [null,{x:5,y:5},{x:100,y:100},{x:-1,y:0}])add('visibility',{visible,focused,bounds:{x:0,y:0,width:100,height:100},actions:[{kind:'park',point},{kind:'restore'},{kind:'restore'},{kind:'park',point},{kind:'destroyed',value:true},{kind:'restore'}]});
for(const delay of [0,14999,15000,15001])for(const dy of [-600,600,0,1.5])add('context',{actions:[{kind:'match',input:'a little more',language:'en',now:0},{kind:'completed',step:{action:'scroll',dy},now:10},{kind:'match',input:'a little more',language:'en',now:10+delay},{kind:'match',input:'a little more',language:'en',now:11+delay}]});
for(const rate of [100,200,16000])add('pcm',{rate,blocks:[[-2,-1,-.5,0,.5,1,2],Array.from({length:rate/50+3},(_,i)=>(i%3-1)*.25)]});
for(const local of [false,true])for(const blocks of [[{sample:0,count:15},{sample:1000,count:3},{sample:0,count:20}],[{sample:1000,count:4},{sample:0,count:20}],[{sample:1000,count:5},{sample:0,count:11},{sample:1000,count:2},{sample:0,count:20}],[{sample:1000,count:5},{sample:0,count:11},{sample:1000,count:2},{sample:0,count:11},{sample:1000,count:2},{sample:0,count:20}]])add('speech',{local,rate:16000,blocks});
for(const provider of ['google','router']){const base={provider,key:'synthetic +/?&',model:'test/model+vision',preferences:'Reply briefly'};for(const method of ['connection','setup','audio','image','text'])for(const handle of [null,'resume-test'])add('wire',{...base,method,handle,data:'AA==',text:'hello'});for(const finished of [false,true])add('wire',{...base,method:'results',finished,data:'AA==',calls:[{id:'test',name:'desktop',response:{output:'ok'}}]});for(const message of [{},{setupComplete:{}},{serverContent:{inputTranscription:{text:'hi'},outputTranscription:{text:'ok'},turnComplete:true}},{serverContent:{turnComplete:true,interactionStatus:'IN_PROGRESS'}},{toolCallCancellation:{ids:['test']},goAway:{}},{type:'session.created'},{type:'session.updated'},{type:'response.done',response:{status:'cancelled'}},{type:'response.done',response:{status:'completed',output:[{type:'function_call',call_id:'id',name:'desktop',status:'completed',arguments:'{"steps":[]}'}]}},{type:'response.done',response:{status:'completed',output:[]}},{type:'conversation.item.input_audio_transcription.completed',transcript:' '},{type:'openrouter.session.cost',cost_dollars:.1},{type:'error'}])add('wire',{...base,method:'read',message});}
save('extra.jsonl',cases);
// Separate deterministic mutation set. It is not statistically independent after
// publication; regenerate with a new seed on the next review.
let seed=Number(process.env.ORACLE_SEED??241215)>>>0;const rand=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/2**32);const held=[];for(let i=0;i<300;i++){const n=Math.floor(rand()*3010);const direction=rand()<.5?'up':'down';const prefix=['','please ','hey opensky, ','could you '][Math.floor(rand()*4)];held.push({op:'local',input:prefix+`scroll ${direction} ${n}`+(rand()<.5?'!':''),language:'en',platform:['linux','win32','darwin'][i%3]});held.push({op:'moved',mode:['sensitive','standard','controller'][i%3],expected:{x:-20,y:80},current:{x:-20+Math.floor(rand()*40)-20,y:80+Math.floor(rand()*40)-20}});held.push({op:'endpoint',name:'whisper',env:{OPENSKY_WHISPER_PORT:String(Math.floor(rand()*70000))}});}
save('held-out.jsonl',held);

}
