"""Device checks and in-session model selection. No credentials stored."""
import json
from pathlib import Path
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .core import DiveError
from .providers import Config, Provider
from .local_voice import LocalVoice
from . import speech


def setup(app):
    if app.active() or app.proposal and app.proposal.action or app.staged or app.live_staged:
        app.status.set('Stop the current request before changing settings.')
        return
    app.silence.set()
    win=tk.Toplevel(app.root)
    win.title('OpenDive · Voice and models')
    win.attributes('-topmost',True)
    win.resizable(False,False)
    win.grab_set()
    box=ttk.Frame(win,padding=18)
    box.pack()
    voice=app.voice_engine
    provider=app.provider
    directory=getattr(voice,'directory',None)
    local='Whisper + Kokoro'
    native='Windows speech'
    modes=[native,local]
    if app.http_voice: modes.append('Whisper HTTP')
    mode=tk.StringVar(value=local if directory else ('Whisper HTTP' if app.whisper else native))
    msg=tk.StringVar(value='Changes apply for this session.')
    selected=tk.StringVar(value=provider.cfg.model if provider else 'Local commands only')
    def row(label):
        ttk.Label(box,text=label,font=('Segoe UI Semibold',10)).pack(anchor='w',pady=(8,3))
    def combo(var,values):
        field=ttk.Combobox(box,textvariable=var,values=values,width=44,state='readonly')
        field.pack(fill='x')
        return field
    row('Assistant model')
    ttk.Label(box,textvariable=selected,wraplength=340).pack(anchor='w')
    new_cfg=None
    def choose():
        nonlocal new_cfg
        path=filedialog.askopenfilename(parent=win,title='Choose a trusted provider profile',filetypes=[('JSON','*.json')])
        if not path: return
        try:
            with open(path,'rb') as f: data=f.read(16385)
            if len(data)>16384: raise ValueError()
            cfg=Config(**json.loads(data))
            url=cfg.url()
            if messagebox.askyesno('Use provider?',f'{cfg.model}\n{url}\nCredential variable: {cfg.key_env}\nUse only a trusted endpoint.',parent=win):
                new_cfg=cfg
                selected.set(cfg.model)
        except (OSError,ValueError,TypeError,DiveError):
            msg.set('Invalid model profile.')
    ttk.Button(box,text='Choose model profile…',command=choose).pack(anchor='w')
    row('Speech engine')
    combo(mode,modes)
    def folder():
        nonlocal directory
        path=filedialog.askdirectory(parent=win,title='Folder containing whisper-small and Kokoro')
        if path:
            directory=Path(path)
            mode.set(local)
            msg.set(str(directory))
    ttk.Button(box,text='Choose offline model folder…',command=folder).pack(anchor='w')
    download_stop=threading.Event()
    def download():
        nonlocal directory
        from .models import DEFAULT, install
        location=directory or DEFAULT
        if not messagebox.askyesno('Download local models?',
                f'Verify or download about 3.8 GB from Hugging Face and GitHub to {location}. '
                'Includes the Windows x64 Vulkan server. Close this dialog to cancel.',parent=win): return
        info=['Checking files…']
        done=threading.Event()
        def run():
            try:
                install(location,progress=lambda v:info.__setitem__(0,v),cancelled=download_stop.is_set)
                info.append(True)
            except ValueError as error: info[0]=str(error)
            except Exception: info[0]='Download stopped. Check the network and available space.'
            finally: done.set()
        def update():
            nonlocal directory
            msg.set(info[0])
            if not done.is_set():
                win.after(160,update)
                return
            install_btn.configure(state='normal')
            if len(info)>1:
                directory=location
                mode.set(local)
        install_btn.configure(state='disabled')
        threading.Thread(target=run,daemon=True).start()
        update()
    install_btn=ttk.Button(box,text='Verify or download models…',command=download)
    install_btn.pack(anchor='w')
    row('Offline microphone and speaker')
    inputs={'Default input':None}
    outputs={'Default output':None}
    try:
        import sounddevice as sd
        for i,d in enumerate(sd.query_devices()):
            name=f"{i} · {d['name']}"
            if d['max_input_channels']: inputs[name]=i
            if d['max_output_channels']: outputs[name]=i
    except Exception:
        sd=None
        msg.set('Install the audio extra for device checks.')
    def device(values,attr):
        current=getattr(voice,attr,None)
        return tk.StringVar(value=next((k for k,v in values.items() if v==current),next(iter(values))))
    mic=device(inputs,'mic')
    speaker=device(outputs,'speaker')
    combo(mic,list(inputs))
    combo(speaker,list(outputs))
    lang=tk.StringVar(value=getattr(voice,'language','en') or 'auto')
    row('Whisper language · Kokoro replies in English')
    combo(lang,['auto','en','hi','ta','te','kn','ml','es','fr','de','ja','zh'])
    style=tk.StringVar(value=getattr(voice,'style','af_heart'))
    combo(style,['af_heart','af_bella','am_michael','am_adam'])
    def engine():
        if mode.get()!=local: return speech
        if not directory or not all((directory/f).is_file() for f in
            ('whisper-small/model.bin','whisper-small/tokenizer.json','whisper-small/config.json',
             'kokoro-v1.0.onnx','voices-v1.0.bin')):
            raise DiveError('Select a complete local speech model folder.')
        candidate=LocalVoice(directory)
        candidate.mic=inputs[mic.get()]
        candidate.speaker=outputs[speaker.get()]
        candidate.style=style.get()
        candidate.language=None if lang.get()=='auto' else lang.get()
        return candidate
    level=ttk.Progressbar(box,length=340)
    level.pack(fill='x',pady=6)
    stream=None
    end=threading.Event()
    peaks=[]
    def finish():
        nonlocal stream
        if stream is not None:
            stream.close()
            stream=None
            msg.set('Microphone detected sound.' if peaks and max(peaks)>.003 else 'No signal. Check the input device.')
            level['value']=0
    def tick():
        if stream is not None:
            level['value']=min(100,1000*max(peaks[-4:],default=0))
            win.after(60,tick)
    def test():
        nonlocal stream
        if stream is not None: return
        peaks.clear()
        try:
            stream=sd.InputStream(device=inputs[mic.get()],channels=1,samplerate=16000,blocksize=512,
                                  callback=lambda data,*args: peaks.append(float(abs(data).max())))
            stream.start()
            msg.set('Speak now · three seconds · audio stays local')
            tick()
            win.after(3000,finish)
        except Exception:
            finish()
            msg.set('Microphone unavailable. Check permissions and device.')
    def preview():
        try: chosen=engine()
        except DiveError as exc:
            msg.set(str(exc))
            return
        end.clear()
        def play():
            try:
                chosen.speak('OpenDive is ready.',end.is_set)
                outcome.append('Preview finished.')
            except DiveError as exc: outcome.append(str(exc))
        outcome=[]
        play_btn.configure(state='disabled')
        msg.set('Preparing voice…')
        threading.Thread(target=play,daemon=True).start()
        def poll():
            if outcome:
                msg.set(outcome[0])
                play_btn.configure(state='normal')
            else: win.after(80,poll)
        poll()
    controls=ttk.Frame(box)
    controls.pack(fill='x')
    ttk.Button(controls,text='Test mic',command=test).pack(side='left')
    play_btn=ttk.Button(controls,text='Play sample',command=preview)
    play_btn.pack(side='left')
    def close():
        end.set()
        finish()
        win.destroy()
    def save():
        try: chosen=engine()
        except DiveError as exc:
            msg.set(str(exc))
            return
        if app.active() or app.closed: return
        if new_cfg:
            try: replacement=Provider(new_cfg)
            except (ValueError,DiveError):
                msg.set('Invalid provider settings.')
                return
            if provider: provider.close()
            app.provider=app.engine.provider=replacement
            app.api.set(False)
            app.dialogue.clear()
            app.update_usage()
        app.voice_engine=chosen
        app.whisper=app.http_voice if mode.get()=='Whisper HTTP' else None
        app.update_route()
        app.busy(False)
        app.status.set('Settings applied. Enable model requests in Options when ready.')
        close()
    ttk.Button(controls,text='Apply',command=save).pack(side='right')
    ttk.Label(box,textvariable=msg,wraplength=340).pack(anchor='w',pady=6)
    win.protocol('WM_DELETE_WINDOW',close)
    win.bind('<Escape>',lambda _:close())
    win.bind('<Destroy>',lambda e:(end.set(),download_stop.set(),finish()) if e.widget==win else None)
