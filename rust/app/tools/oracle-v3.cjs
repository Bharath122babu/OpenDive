// Direct calls into the supplied original. All external effects are scripted;
// no network, screen, microphone, credential store or desktop interaction.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),Module=require('node:module');
const source=path.resolve(process.env.OPENSKY_ORIGINAL || path.join(__dirname,'..'));
const load=n=>require(path.join(source,'app',n));
const providers=load('providers'),i18n=load('i18n'),local=load('local-services');
const originalLoad=Module._load;Module._load=function(id,...args){if(id==='ws')return class{constructor(){throw Error('Network forbidden');}};return originalLoad.call(this,id,...args);};
let OpenRouter,Vercel,CustomGateway,gatewayModels,ChatCompletions,instructions;
try{({OpenRouter}=load('openrouter'));({Vercel,CustomGateway,gatewayModels}=load('vercel'));ChatCompletions=load('chat-completions');({instructions}=load('realtime'));}finally{Module._load=originalLoad;}
function storage(q,events){return {isEncryptionAvailable:()=>{events.push('available');return q.storage?.available??true;},getSelectedStorageBackend:()=>{events.push('backend');return q.storage?.backend??'mock';},encryptString:s=>{events.push('encrypt');return Buffer.from('mock:'+s);},decryptString:b=>{events.push('decrypt');const s=b.toString();if(!s.startsWith('mock:'))throw Error('Invalid mock ciphertext');return s.slice(5);}};}
function layout(q){
  const callbacks={};const label={offsetWidth:q.size?.width,offsetHeight:q.size?.height,style:{},getBoundingClientRect:()=>q.bounds};let below=false;
  const el={style:{},append:()=>{},replaceChildren:()=>{},classList:{toggle:(_,value)=>below=value}};
  let created=0;const document={body:{append:()=>{},replaceChildren:()=>{}},createElement:()=>created++===0?el:label};
  vm.runInNewContext(['label.js','overlay.js'].map(name=>fs.readFileSync(path.join(source,'app',name),'utf8')).join('\n'),{sky:{on:(event,fn)=>callbacks[event]=fn},document,innerWidth:q.viewport.width,innerHeight:q.viewport.height});
  callbacks.mark(q.op==='label_layout'?{action:'label',...q.step,text:'sample'}:{action:'box',x:0,y:0,w:20,h:20,text:'sample'});
  return {...(q.op==='label_layout'?{below}:{}),left:parseFloat(label.style.left),top:parseFloat(label.style.top)};
}
const permission=load('permissions');
const LocalVision=load('local-vision');
// Evaluate the original private helper with the actual module imports.
const visionMarker=vm.runInNewContext(fs.readFileSync(path.join(source,'app/local-vision.js'),'utf8')+'\n;marker',{require:id=>id==='./realtime'?{instructions}:load(id.slice(2)),module:{exports:{}}});
function sync(q){switch(q.op){
case 'permissions':return permission.permissions(q.platform,{getMediaAccessStatus:id=>q[id==='microphone'?'mic':'screen'],isTrustedAccessibilityClient:()=>q.trusted},q.hypr,q.env,id=>q.bins.includes(id));
case 'vision_marker':return visionMarker(q.content,q.text);
case 'ui_language':return i18n.language(q.locale);
case 'translate':return i18n.translate(q.locale,q.text,q.values);
case 'label_layout':case 'mark_label_layout':return layout(q);
case 'router_models':return providers.routerModels(q.data);
case 'router_options':return OpenRouter.prototype.options.call({model:q.model});
case 'save_config':case 'read_key':{const events=[];try{const result=q.op==='save_config'?providers.saveConfig(q.config,q.prefs,storage(q,events),q.env):providers.readKey(q.id,q.config,storage(q,events),q.env);return {result,events};}catch(e){return {error:e.message,events};}}
 default:throw Error('Unknown operation');}}
async function dispatch(q){switch(q.op){
case 'microphone':{const events=[];let error=null;try{await permission.requestMicrophone({getMediaAccessStatus:()=>{events.push('status');return q.status;},askForMediaAccess:async()=>{events.push('ask');return q.granted;}},q.openSettings?async()=>{events.push('settings');}:undefined);}catch(e){error=e.message;}return {events,error};}
case 'vision_complete':{let request=null;const vision=new LocalVision(null,{provider:q.provider,model:q.model},async(url,opt)=>{request={url,method:opt.method,redirect:opt.redirect,headers:opt.headers,body:JSON.parse(opt.body)};const r=q.response;if(r.error)throw Error(r.error);const status=r.status??200;return {status,ok:status>=200&&status<300,json:async()=>r.body};});try{const result=await vision.complete(q.messages,q.point,new AbortController().signal);return {request,result};}catch(e){return {request,error:e.message};}}
case 'gateway_models':return gatewayModels(async()=>({ok:true,json:async()=>({data:q.data})}));
case 'studio_result':case 'ollama_result':case 'ready_result':{
 const request=async()=>{if(q.failed)throw Error('fetch failed');return {ok:true,json:async()=>q.data};};
 if(q.op==='studio_result')return local.studioModel(request);
 if(q.op==='ollama_result')return local.verifyOllama(q.model,request);
 return local.ready(q.name,request);
}
case 'tags':{const result=await local.discover('ollama',async()=>({ok:true,json:async()=>q.data}),false);return result.models;}
case 'transcript':return local.transcribe('data:audio/wav;base64,AA==',async()=>({ok:true,json:async()=>({text:q.text})}),new AbortController().signal,q.language);
case 'chat_trace':{
 const events=[];let frame=0,req=0,act=0,client;
 const add=(event,value=null)=>events.push({event,value});
 const callbacks={model:q.model,preferences:q.preferences,baseUrl:q.baseUrl,arm:()=>add('arm'),status:x=>add('status',x),frame:async()=>{const n=frame++;add('frame');if(q.abort===`frame:${n}`)client.turn.abort();if(n>=q.frames.length)throw Error('No scripted frame');return q.frames[n];},act:async steps=>{add('act',steps);const n=act++;if(q.abort===`act:${req-1}`)client.turn.abort();return q.results?.[n];},done:x=>add('done',x),error:x=>add('error',x),cancel:()=>add('cancel'),prepare:()=>{}};
 const request=async(url,opt)=>{const n=req++;add('request',{url,method:opt.method,redirect:opt.redirect,headers:opt.headers,body:JSON.parse(opt.body)});if(q.abort===`request:${n}`)client.turn.abort();const r=q.responses[n];if(!r)throw Error('No scripted response');if(r.error)throw Error(r.error);const status=r.status??200;return {status,ok:status>=200&&status<300,json:async()=>r.body};};
 const Provider={openrouter:OpenRouter,vercel:Vercel,custom:CustomGateway}[q.provider];client=new Provider(q.key,callbacks,request);client.history=structuredClone(q.history??[]);
 // This unit covers direct audio and typed requests, not local Whisper orchestration.
 client.speech.recognize=null;
 await client.ask(q.text,q.audio);return {events,history:client.history};
}
default:return sync(q);}}
function recordSync(q){try{return {query:q,expected:{ok:sync(q)??null}};}catch(e){return {query:q,expected:{error:e.message}};}}
async function record(q){try{return {query:q,expected:{ok:(await dispatch(q))??null}};}catch(e){return {query:q,expected:{error:e.message}};}}
module.exports={recordSync,record};
if(require.main===module)(async()=>{
 const out=process.argv[2]||path.join(__dirname,'../fixtures');const qs=[];const add=(op,x)=>qs.push({op,...x});
 for(const locale of ['ko','KO','ko-KR','ko_KR','korean','en','ko-','ko_','',null,42,['ko']])add('ui_language',{locale});
 const dict=JSON.parse(vm.runInNewContext(fs.readFileSync(path.join(source,'app/i18n.js'),'utf8')+'\n;JSON.stringify(korean)'));
 fs.writeFileSync(path.join(out,'korean.json'),JSON.stringify(dict)+'\n');
 for(const text of [...Object.keys(dict),'untranslated {provider} {missing}','{name} {name} {X} {num_1}',null,42,[],{}])for(const locale of ['ko','en'])add('translate',{locale,text,values:{provider:'Test',name:['a',null,5],language:'Hindi',error:'Oops'}});
 for(const width of [320,1920])for(const height of [180,1080])for(const x of [0,1,500,999,1000])for(const y of [0,30,500,999,1000])add('label_layout',{viewport:{width,height},step:{x,y},size:{width:250,height:90}});
 for(const top of [-40,0,10,200])for(const right of [10,312,330])add('mark_label_layout',{viewport:{width:320,height:180},bounds:{top,right,bottom:top+60}});
 const ids=['zeta/x','alpha/x','alpha/X','a/x:batch','a/x-batch','a/x/batch','a/x_1','a/x-1','a/x.1','a/x:1','a/x@1','a/x+1','a/x/1'];
 const router=ids.map((id,i)=>({id,architecture:{input_modalities:i%3===0?['image','audio']:['image']},supported_parameters:i===0?[]:['tools']}));
 const gateway=ids.map((id,i)=>({id,type:'language',modalities:{input:['image'],output:['text']},...(i%2?{tags:['tool-use']}:{supported_parameters:['tools']})}));
 for(const data of [[],router,[...router].reverse(),[...router,{id:'text-only',architecture:{input_modalities:['text']},supported_parameters:['tools']} ]])add('router_models',{data});
 for(const data of [[],gateway,[...gateway].reverse(),[...gateway,{id:'no-tools',type:'language',modalities:{input:['image'],output:['text']},supported_parameters:[],tags:['tool-use']}]])add('gateway_models',{data});
 for(const model of ['google/gemini-3.5-flash','google/gemini-4-neon','google/gemini-4-neon-fast','other'])add('router_options',{model});
 const defaults=providers.defaults;const config={customBaseUrl:'https://example.test/v1',customSecret:Buffer.from('mock:https://example.test/v1\nsynthetic-key').toString('base64'),speed:'priority',localVoice:true};
 for(const provider of [...Object.keys(defaults),'bad'])for(const key of ['','sk-or-mock','sk-mock','vck_mock','AIzaMock','AQ.mock','vcp_mock'])for(const remove of [false,true])add('save_config',{config,env:{},prefs:{provider,model:defaults[provider]||'test/model',key,remove,preferences:'Hello',language:'en',baseUrl:'https://example.test/v2',autoListen:true,slow:true,speed:'ultrafast',localVoice:false}});
 for(const provider of ['api','custom','gemini','vercel','openrouter'])for(const storage of [{available:false},{available:true,backend:'basic_text'}])add('save_config',{config:{},env:{},storage,prefs:{provider,model:defaults[provider]||'test/model',key:provider==='openrouter'?'sk-or-mock':'mock-key',preferences:'',baseUrl:'https://example.test/v1'}});
 for(const [id,slot,envKey] of [['api','secret','OPENAI_API_KEY'],['custom','customSecret','OPENSKY_CUSTOM_API_KEY'],['gemini','geminiSecret','GEMINI_API_KEY'],['routerlive','routerSecret','OPENROUTER_API_KEY'],['unknown','secret','NONE']])for(const env of [{},{[envKey]:'synthetic-env',OPENSKY_CUSTOM_BASE_URL:'https://example.test/v1'},{[envKey]:'synthetic-env',OPENSKY_CUSTOM_BASE_URL:'https://other.test'}])for(const stored of ['mock:synthetic','mock:https://example.test/v1\nsynthetic','mock:https://other.test\nsynthetic','invalid',''])add('read_key',{id,config:{...config,[slot]:Buffer.from(stored).toString('base64')},env});
 for(const data of [{},{data:[]},{data:[{id:'local vision',owned_by:'monstarx-studio',capabilities:{vision:true}}]},{data:[{id:'local vision',owned_by:'monstarx-studio',capabilities:{vision:false}}]},{data:[{id:'remote',owned_by:'someone'}]}])for(const failed of [true,false])add('studio_result',{data,failed,env:{}});
 for(const model of ['qwen3-vl:2b-instruct','cloud','a/cloud','bad model'])for(const data of [{},{capabilities:['vision']},{capabilities:['vision'],remote_host:'example.test'},{capabilities:['vision'],remote_model:'cloud'}])for(const failed of [false,true])add('ollama_result',{model,data,failed});
 for(const name of ['whisper','minicpm'])for(const data of [{},{status:'ok'},{status:'ok',engine:'comni',opensky_local:true},{status:'ok',engine:'comni',opensky_local:false}])add('ready_result',{name,data,env:{}});
 for(const data of [{},{models:[{name:'local'},{name:'a/cloud'},{name:'remote',remote_host:'x'},{name:'other',remote_model:true},{name:'模型'}]}])add('tags',{data});
 for(const language of ['en','ko','ja','ar','hi','auto','zh-Hans'])for(const text of [' hello!  ','Thank you.','[noise]','(music)','♪ song','You','thanks for watching','a.b.','',null,42,'데스크톱, 계산기, 브라우저, 메일, 설정, 달력.','デスクトップ、電卓、ブラウザ、メール、設定、カレンダー。'])add('transcript',{language,text});
 const answer=content=>({body:{choices:[{message:{role:'assistant',content}}]}});const call=(steps,id='call-1',name='desktop')=>({body:{choices:[{message:{role:'assistant',tool_calls:[{id,function:{name,arguments:JSON.stringify({steps})},type:'function'}]}}]}});
 const base={provider:'openrouter',model:'google/gemini-4-neon',key:'synthetic-key',preferences:'Test',text:'Explain this screen',audio:null,frames:['data:image/jpeg;base64,AA==','data:image/jpeg;base64,AQ=='],results:['Test result'],history:[]};
 for(const provider of ['openrouter','vercel','custom'])for(const responses of [[answer('Hello')],[{status:401}],[{status:402}],[{status:429}],[{status:500}],[{error:'fetch failed'}],[{body:{}}],[answer('   ')],[call([{action:'wait'}]),answer('Done')],[call([])],[call([{action:'unsupported'}])],[call([{action:'wait'}],'','desktop')],[call([{action:'wait'}],'a','wrong')]])add('chat_trace',{...base,provider,baseUrl:'https://example.test/v1',responses});
 for(const abort of ['frame:0','request:0','act:0','frame:1','request:1'])add('chat_trace',{...base,abort,responses:[call([{action:'wait'}]),answer('Done')]});
 add('chat_trace',{...base,history:Array.from({length:8},(_,i)=>({role:i%2?'assistant':'user',content:String(i)})),responses:[answer('Hello')]});
 add('chat_trace',{...base,text:null,audio:'data:audio/wav;base64,AA==',responses:[answer('Hello')]});
 add('chat_trace',{...base,frames:Array(20).fill(base.frames[0]),responses:Array.from({length:20},(_,i)=>call([{action:'wait'}],`call-${i}`)),results:Array(20).fill('')});
 for(const mic of ['granted','denied','restricted','not-determined'])for(const screen of ['granted','denied'])for(const trusted of [true,false])add('permissions',{platform:'darwin',mic,screen,trusted,bins:[],env:{}});
 add('permissions',{platform:'win32',bins:[],env:{}});
 for(const hypr of [true,false])for(const env of [{},{WAYLAND_DISPLAY:'wayland-0'}])for(const bins of [[],['xdotool'],['hyprctl','wtype','wlrctl'],['hyprctl','wtype','wlrctl','grim']])add('permissions',{platform:'linux',hypr,env,bins});
 for(const status of ['granted','denied','restricted','not-determined'])for(const granted of [true,false])for(const openSettings of [true,false])add('microphone',{status,granted,openSettings});
 for(const content of ['[0,0]','[1000,1000]','[(10, 20)]','[ 1, 2 ]','[1001,0]','[10000,0]','[-1,2]','[1.2,3]','[1,2,3]','(1,2)','[001,002]',' [ 1,2 ] ', 'No'])for(const text of ['target',''])add('vision_marker',{content,text});
 for(const provider of ['studio','ollama'])for(const point of [true,false])for(const response of [{body:{choices:[{message:{content:'[1,2]'}}],message:{content:'[1,2]'}}},{status:500},{body:{}},{error:'fetch failed'}])add('vision_complete',{provider,point,model:'local-vision',messages:[{role:'user',content:'test'}],response,env:{}});
 const first=await Promise.all(qs.map(record));const second=await Promise.all(qs.map(record));
 if(JSON.stringify(first)!==JSON.stringify(second))throw Error('Unstable recordings');
 const syncOps=new Set(['ui_language','translate','label_layout','mark_label_layout','router_models','router_options','save_config','read_key','permissions','vision_marker']);
 for(const [name,rows] of [['v3-sync.jsonl',first.filter(r=>syncOps.has(r.query.op))],['v3-effects.jsonl',first.filter(r=>!syncOps.has(r.query.op))]]){fs.writeFileSync(path.join(out,name),rows.map(r=>JSON.stringify(r)).join('\n')+'\n');console.log(name,rows.length);}
 const prompt=fs.readFileSync(path.join(out,'instructions.txt'),'utf8');if(prompt.trimEnd()!==instructions)throw Error('Instructions mismatch');
})().catch(e=>{console.error(e);process.exitCode=1});
