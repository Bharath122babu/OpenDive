"""Bounded HTTP adapters. Credentials never persisted; no redirects or retries."""
from dataclasses import dataclass
from urllib.parse import urlsplit, quote
import base64, ipaddress, json, math, os, re, threading, time
import requests
from .core import DiveError

_ACTION_RESPONSE_SCHEMA = {
    'type': 'object',
    'properties': {
        'message': {'type': 'string'},
        'action': {
            'type': ['object', 'null'],
            'properties': {
                'kind': {'type': 'string', 'enum': ['click', 'point', 'scroll', 'press', 'type']},
                'x': {'type': 'integer'}, 'y': {'type': 'integer'},
                'amount': {'type': 'integer'}, 'key': {'type': 'string'},
                'text': {'type': 'string'},
            },
            'required': ['kind'],
            'additionalProperties': False,
        },
    },
    'required': ['message', 'action'],
    'additionalProperties': False,
}

@dataclass(frozen=True)
class Config:
    protocol: str
    endpoint: str # exact endpoint; Gemini {model} placeholder supported
    model: str
    key_env: str='OPENDIVE_API_KEY'
    max_output: int=512
    max_calls: int=12
    max_image_bytes: int=500_000
    max_session_image_bytes: int=3_000_000
    max_input_chars: int=5000
    token_field: str='max_tokens'
    vision: bool=True
    max_session_output_tokens: int=6144
    max_session_request_bytes: int=6_000_000
    input_usd_per_million: float | None=None
    output_usd_per_million: float | None=None
    gemini_thinking_level: str | None = None
    gemini_action_schema: bool = False
    gemini_media_resolution: str | None = None
    chat_json_mode: bool = False
    capture_max_edge: int | None = None
    read_timeout_seconds: int = 15
    def __post_init__(self):
        if self.protocol not in ('openai','anthropic','gemini','responses'): raise DiveError('Unknown API dialect')
        if not re.fullmatch(r'[A-Za-z0-9_.:/-]{1,200}',self.model): raise DiveError('Invalid model identifier')
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,127}',self.key_env): raise DiveError('Invalid credential environment variable')
        if self.token_field not in ('max_tokens','max_completion_tokens'): raise DiveError('Invalid output token field')
        for value,lo,hi in [(self.max_output,64,4096),(self.max_calls,1,100),(self.max_image_bytes,1,2_000_000),(self.max_session_image_bytes,1,20_000_000),(self.max_input_chars,2000,16000)]:
            if type(value) is not int or not lo<=value<=hi: raise DiveError('Invalid request limit')
        for price in (self.input_usd_per_million,self.output_usd_per_million):
            if price is not None and (type(price) not in (float,int) or not math.isfinite(price) or not 0<=price<=100000): raise DiveError('Invalid optional price')
        if type(self.vision) is not bool: raise DiveError('vision must be boolean')
        if type(self.read_timeout_seconds) is not int or not 2 <= self.read_timeout_seconds <= 60:
            raise DiveError('Read timeout must be 2–60 seconds')
        if self.gemini_thinking_level is not None and (self.protocol != 'gemini' or self.gemini_thinking_level not in ('minimal','low','medium','high')):
            raise DiveError('Invalid Gemini thinking level')
        if type(self.gemini_action_schema) is not bool or (self.gemini_action_schema and self.protocol != 'gemini'):
            raise DiveError('Gemini action schema requires the Gemini protocol')
        if self.gemini_media_resolution is not None and (self.protocol != 'gemini' or self.gemini_media_resolution not in ('low','medium','high')):
            raise DiveError('Invalid Gemini media resolution')
        if type(self.chat_json_mode) is not bool or (self.chat_json_mode and self.protocol != 'openai'):
            raise DiveError('Chat JSON mode requires Chat Completions')
        if self.capture_max_edge is not None and (type(self.capture_max_edge) is not int or not 320 <= self.capture_max_edge <= 1920):
            raise DiveError('Invalid configured image edge; use 320–1920')
        for value,lo,hi in [(self.max_session_output_tokens,64,409600),(self.max_session_request_bytes,1024,50_000_000)]:
            if type(value) is not int or not lo<=value<=hi: raise DiveError('Invalid session limit')
        self.url()
    def url(self):
        url=self.endpoint.replace('{model}',quote(self.model,safe=''))
        try: u=urlsplit(url); port=u.port
        except ValueError: raise DiveError('Invalid endpoint') from None
        if not u.hostname or u.username or u.password or u.fragment or u.query or any(c.isspace() for c in url): raise DiveError('Endpoint must not contain credentials, query or fragment')
        try: loopback=ipaddress.ip_address(u.hostname).is_loopback
        except ValueError: loopback=u.hostname=='localhost'
        if u.scheme!='https' and not (u.scheme=='http' and loopback): raise DiveError('HTTPS required except literal loopback/localhost')
        return url

@dataclass
class Usage:
    calls: int=0
    image_bytes: int=0
    input_tokens: int=0
    output_tokens: int=0
    unknown_usage: int=0
    last_ms: float=0
    request_bytes: int=0
    reserved_output_tokens: int=0
    reported_cost_credits: float=0
    cost_reports: int=0

class Provider:
    def __init__(self, config, session=None):
        self.cfg=config; self.usage=Usage(); self.lock=threading.Lock()
        self.session=session or requests.Session(); self.session.trust_env=False
    def close(self): self.session.close()
    def estimated_known_usd(self):
        c=self.cfg; u=self.usage
        if c.input_usd_per_million is None or c.output_usd_per_million is None: return None
        return (u.input_tokens*c.input_usd_per_million+u.output_tokens*c.output_usd_per_million)/1_000_000
    def record_usage(self, obj, host):
        protocol = self.cfg.protocol
        if protocol == 'gemini':
            data = obj.get('usageMetadata') or {}
            prompt = data.get('promptTokenCount')
            output = data.get('candidatesTokenCount', 0)
            thoughts = data.get('thoughtsTokenCount', 0)
            if type(output) is int and output >= 0 and type(thoughts) is int and thoughts >= 0:
                output += thoughts
            else:
                output = None
        else:
            data = obj.get('usage') or {}
            if protocol == 'openai':
                prompt, output = data.get('prompt_tokens'), data.get('completion_tokens')
            else:
                prompt, output = data.get('input_tokens'), data.get('output_tokens')
        if all(type(n) is int and n >= 0 for n in (prompt, output)):
            self.usage.input_tokens += prompt
            self.usage.output_tokens += output
            self.usage.unknown_usage -= 1
        if protocol == 'openai' and host == 'openrouter.ai':
            cost = data.get('cost')
            if type(cost) in (int,float) and 0 <= cost < math.inf:
                self.usage.reported_cost_credits += cost
                self.usage.cost_reports += 1
    def ask(self, system, text, frame=None, *, json_schema=None):
        c=self.cfg; u=self.usage
        if len(system)+len(text)>c.max_input_chars: raise DiveError('Input exceeds session policy')
        if frame and not c.vision: raise DiveError('Provider configured as text-only')
        size=len(frame.payload) if frame else 0
        if size>c.max_image_bytes: raise DiveError('Image too large; lower screen resolution')
        with self.lock:
            if u.calls>=c.max_calls or u.image_bytes+size>c.max_session_image_bytes: raise DiveError('Session request/image budget exhausted')
            key=os.environ.get(c.key_env,''); url=c.url()
            location = urlsplit(url)
            if location.scheme=='https' and not key: raise DiveError('Set the configured API key environment variable')
            headers={'Content-Type':'application/json','Accept':'application/json'}
            img=base64.b64encode(frame.payload).decode('ascii') if frame else None
            if c.protocol=='openai':
                if key: headers['Authorization']='Bearer '+key
                parts=[{'type':'text','text':text}]
                if img: parts.append({'type':'image_url','image_url':{'url':'data:'+frame.mime+';base64,'+img}})
                payload={'model':c.model,'messages':[{'role':'system','content':system},{'role':'user','content':parts if img else text}],c.token_field:c.max_output,'stream':False}
                if json_schema and url=='http://127.0.0.1:18765/v1/chat/completions':
                    payload['response_format']={'type':'json_object','schema':json_schema}
                    payload['temperature']=0
                elif c.chat_json_mode:
                    payload['response_format'] = {'type':'json_object'}
            elif c.protocol=='responses':
                if key: headers['Authorization']='Bearer '+key
                parts=[{'type':'input_text','text':text}]
                if img: parts.append({'type':'input_image','image_url':'data:'+frame.mime+';base64,'+img})
                payload={'model':c.model,'instructions':system,'input':[{'role':'user','content':parts}], 'max_output_tokens':c.max_output,'store':False,'stream':False}
            elif c.protocol=='anthropic':
                headers.update({'x-api-key':key,'anthropic-version':'2023-06-01'})
                parts=[{'type':'text','text':text}]
                if img: parts.append({'type':'image','source':{'type':'base64','media_type':frame.mime,'data':img}})
                payload={'model':c.model,'system':system,'messages':[{'role':'user','content':parts}],'max_tokens':c.max_output}
            else:
                headers['x-goog-api-key']=key
                parts=[{'text':text}]
                if img: parts.append({'inline_data':{'mime_type':frame.mime,'data':img}})
                payload={'systemInstruction':{'parts':[{'text':system}]},'contents':[{'role':'user','parts':parts}],'generationConfig':{'maxOutputTokens':c.max_output,'responseMimeType':'application/json'}}
                if c.gemini_thinking_level is not None:
                    payload['generationConfig']['thinkingConfig'] = {'thinkingLevel': c.gemini_thinking_level}
                if json_schema is not None or c.gemini_action_schema:
                    payload['generationConfig']['responseJsonSchema'] = json_schema or _ACTION_RESPONSE_SCHEMA
                if img and c.gemini_media_resolution is not None:
                    payload['generationConfig']['mediaResolution'] = 'MEDIA_RESOLUTION_' + c.gemini_media_resolution.upper()
            body=json.dumps(payload,ensure_ascii=True,separators=(',',':')).encode('utf-8')
            if u.request_bytes+len(body)>c.max_session_request_bytes or u.reserved_output_tokens+c.max_output>c.max_session_output_tokens: raise DiveError('Session request/output budget exhausted')
            u.request_bytes+=len(body); u.reserved_output_tokens+=c.max_output
            u.calls+=1; u.image_bytes+=size; u.unknown_usage+=1; started=time.monotonic()
            try:
                with self.session.post(url,data=body,headers=headers,timeout=(5,c.read_timeout_seconds),
                                       stream=True,allow_redirects=False) as r:
                    if r.status_code!=200: raise DiveError(f'Provider HTTP {r.status_code}; no retry')
                    data=bytearray()
                    for chunk in r.iter_content(8192):
                        if len(data)+len(chunk)>256_000 or time.monotonic()-started>c.read_timeout_seconds+10:
                            raise DiveError('Response exceeded size/time budget')
                        data.extend(chunk)
                obj=json.loads(data)
                self.record_usage(obj, location.hostname)
                if c.protocol=='openai':
                    choice=obj['choices'][0]
                    if choice.get('finish_reason') not in (None,'stop'): raise DiveError('Incomplete or tool response')
                    answer=choice['message']['content']
                elif c.protocol=='responses':
                    if obj.get('status')!='completed': raise DiveError('Incomplete or blocked response')
                    items=obj['output']; parts=[]
                    for item in items:
                        if item.get('type')=='reasoning': continue
                        if item.get('type')!='message' or item.get('role')!='assistant': raise DiveError('Unexpected response item')
                        for part in item['content']:
                            if part.get('type')!='output_text': raise DiveError('Unexpected response part')
                            parts.append(part['text'])
                    answer=''.join(parts)
                elif c.protocol=='anthropic':
                    if obj.get('stop_reason') not in (None,'end_turn','stop_sequence'): raise DiveError('Incomplete or tool response')
                    answer=''.join(x['text'] for x in obj['content'] if x['type']=='text')
                else:
                    choice=obj['candidates'][0]
                    if choice.get('finishReason') not in (None,'STOP'): raise DiveError('Incomplete or blocked response')
                    answer=''.join(x['text'] for x in choice['content']['parts'] if 'text' in x and not x.get('thought'))
                if not isinstance(answer,str): raise DiveError('Missing textual response')
                return answer
            except (requests.RequestException,ValueError,KeyError,TypeError,IndexError,AttributeError,RecursionError): raise DiveError('Provider transport or response error; check configuration') from None
            finally: u.last_ms=round((time.monotonic()-started)*1000,1)
