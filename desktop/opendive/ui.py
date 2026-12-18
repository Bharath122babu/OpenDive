"""Small explicit desktop control panel. GUI and screen I/O are separated from inference."""
import io, os, queue, re, subprocess, sys, threading, time, tkinter as tk
from tkinter import messagebox
from . import speech
from PIL import Image, ImageTk, ImageDraw
from .core import Engine, DiveError, local
from .voice import record, transcribe
from .ocr import query
from . import session, settings
from .agent import DesktopSession, is_local_vision
from .applications import split_request
from .local_voice import LocalVoice
from .guide import highlight



def describe_action(action):
    if action.kind in ('click', 'point'):
        return f'{action.kind.capitalize()} at ({action.x}, {action.y}) on the reviewed image.'
    if action.kind == 'scroll':
        direction = 'up' if action.amount > 0 else 'down'
        return f'Scroll {direction} {abs(action.amount)} tick(s).'
    if action.kind == 'press':
        return f'Press {action.key}.'
    if action.kind == 'type':
        return f'Type this exact text:\n{action.text}'
    if action.kind == 'open':
        return f'Open the {action.app}.'
    return ''


class App:
    def __init__(self, root, backend, provider=None, whisper=None, *, live=None, voice_engine=None):
        self.root=root; self.backend=backend; self.provider=provider; self.whisper=whisper
        self.voice_engine = voice_engine or speech
        self.goal=None
        self.desktop_session=DesktopSession()
        self.http_voice=whisper
        self.dialogue=session.Dialogue()
        self.history=tk.BooleanVar()
        self.continuous=tk.BooleanVar()
        self.automatic=tk.BooleanVar()
        self.tools_mode=tk.BooleanVar()
        self.barge_in=tk.BooleanVar()
        self.quick_point=tk.BooleanVar()
        self.conversing=False
        self.context_request=None
        self.queue_steps=[]
        self.progress=None
        self.marker=None
        self.resume_job=None
        self.fragment=''
        self.live = live
        self.live_staged = None
        self.live_button = None
        self.engine=Engine(backend,provider); self.events=queue.Queue(maxsize=8); self.proposal=None; self.worker=None; self.seq=0; self.closed=False; self.timer=None; self.staged=None
        self.keyboard_stop = threading.Event()
        self.stop_hotkey = None
        self.worker_kind = None
        self.blender_result = None
        self.workflow_result = None
        self.preview_data = None

        if getattr(backend, 'windows', None):
            from .windows import StopHotkey
            self.stop_hotkey = StopHotkey(self.stop_from_keyboard)
        self.build_workspace()
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.bind('<Escape>', lambda event: self.stop())
        root.bind('<Control-Return>', self.prepare_shortcut)
        self.poll_id = root.after(50, self.poll)

    def build_workspace(self):
        root=self.root
        root.title('OpenDive')
        root.overrideredirect(True)
        root.attributes('-topmost',True)
        bg,ink,mint='#101521','#f2f6ff','#72efcf'
        key='#010203' if sys.platform=='win32' else bg
        root.configure(bg=key)
        if sys.platform=='win32': root.attributes('-transparentcolor',key)
        self.phase=tk.StringVar(value='OpenDive')
        self.status=tk.StringVar(value='What would you like to do?')
        self.route=tk.StringVar(value='Local commands')
        self.usage=tk.StringVar(value='0 HTTP model calls')
        self.api,self.screen,self.workflow_cloud,self.live_window=[tk.BooleanVar() for _ in range(4)]
        self.read_aloud=tk.BooleanVar(value=sys.platform=='win32')
        self.speaker=None
        self.silence=threading.Event()
        self.from_voice=False
        font=('Segoe UI',10)
        bar=tk.Canvas(root,height=54,bg=key,highlightthickness=0)
        bar.pack(fill='x')
        row=tk.Frame(bar,bg=bg)
        def button(parent,label,fn,color=ink,fill=bg):
            return tk.Button(parent,text=label,command=fn,bg=fill,fg=color,relief='flat',
                             activebackground='#364259',activeforeground='white',bd=0,
                             highlightthickness=0,padx=9,pady=5,cursor='hand2',font=font)
        self.wave=tk.Canvas(row,width=32,height=32,bg=bg,highlightthickness=0,cursor='fleur')
        self.wave.pack(side='left',padx=(0,5))
        state=tk.Label(row,textvariable=self.phase,width=12,anchor='w',font=('Segoe UI Semibold',10),
                       bg=bg,fg=ink,cursor='fleur')
        state.pack(side='left')
        for widget in (self.wave,state,bar):
            widget.bind('<Button-1>',self.drag_start)
            widget.bind('<B1-Motion>',self.drag_move)
        self.voice_btn=button(row,'Talk',self.voice,bg,mint)
        self.voice_btn.pack(side='left',padx=4)
        self.toggle=button(row,'Chat',self.toggle_panel)
        self.toggle.pack(side='left')
        button(row,'Stop',self.stop,'#ff9eab').pack(side='left')
        button(row,'×',self.close,'#c2c7da').pack(side='left')
        row.update_idletasks()
        width=row.winfo_reqwidth()+38
        bar.configure(width=width)
        for x in (0,width-54):
            bar.create_oval(x,0,x+54,54,fill=bg,outline='')
        bar.create_rectangle(27,0,width-27,54,fill=bg,outline='')
        bar.create_window(width//2,27,window=row)
        root.geometry(f'+{max(0,(root.winfo_screenwidth()-width)//2)}+16')
        panel=self.panel=tk.Frame(root,bg=bg,padx=14,pady=12)
        def label(parent,var):
            tk.Label(parent,textvariable=var,font=('Segoe UI',9),fg='#bac5de',bg=bg,
                     wraplength=width-32,justify='left',anchor='w').pack(fill='x')
        label(panel,self.route)
        self.trace=tk.StringVar(value='Ready · No task in progress')
        self.meter=tk.Canvas(panel,height=5,bg=bg,highlightthickness=0)
        self.meter.pack(fill='x',pady=(9,5))
        self.segments=[self.meter.create_rectangle(i*(width-30)/8,0,(i+1)*(width-30)/8-3,5,
                       fill='#343c50',outline='') for i in range(8)]
        tk.Label(panel,textvariable=self.trace,bg=bg,fg=mint,font=('Segoe UI',9),anchor='w').pack(fill='x')
        self.text=tk.Text(panel,width=1,height=2,wrap='word',bg='#262b38',fg=ink,insertbackground=mint,
                          font=('Segoe UI',11),bd=0,padx=8,pady=7,highlightthickness=0)
        self.text.pack(fill='x',pady=8)
        self.text.bind('<Return>',self.prepare_shortcut)
        tools=tk.Frame(panel,bg=bg)
        tools.pack(fill='x')
        self.plan_btn=button(tools,'Send',self.prepare,bg,mint)
        self.plan_btn.pack(side='right')
        button(tools,'Options',self.toggle_model_options).pack(side='left')
        button(tools,'Read',self.read_reply,mint).pack(side='left')
        self.continue_btn=button(tools,'Resume',lambda:self.prepare_text('continue'),mint)
        if self.live:
            self.live_button=button(tools,'Live',self.start_live,mint)
            self.live_button.pack(side='left')
        self.model_options=tk.Frame(panel,bg=bg)
        def check(text,var,command=None):
            tk.Checkbutton(self.model_options,text=text,variable=var,command=command,anchor='w',
                           bg=bg,fg=ink,selectcolor='#273347',activebackground=bg,activeforeground=mint,
                           font=font).pack(fill='x')
        if sys.platform=='win32': check('Speak replies after Talk',self.read_aloud)
        if is_local_vision(self.provider):
            check('Manual tools and file workflows',self.tools_mode,self.change_mode)
        else:
            check('Use model for other requests',self.api,self.update_route)
        check('Review a screenshot before sharing',self.screen)
        check('Interpret file workflows from text',self.workflow_cloud)
        check('Remember four text turns',self.history,self.memory_changed)
        check('Conversation · use headphones',self.continuous,self.end_conversation)
        check('Run reviewed scroll / point sequence',self.automatic)
        if isinstance(self.voice_engine,LocalVoice):
            check('Listen for corrections during local planning',self.barge_in)
        check('Allow named pointer moves after consent',self.quick_point)
        more=tk.Frame(self.model_options,bg=bg)
        more.pack(fill='x')
        button(more,'Voice & models',lambda:settings.setup(self),mint).pack(side='left')
        button(more,'Forget',self.forget).pack(side='right')
        label(self.model_options,self.usage)
        if self.live: check('Include reviewed window in Live',self.live_window,self.live_scope_changed)
        self.keys=tk.StringVar(value='Stop anywhere · Ctrl+Alt+Esc' if self.stop_hotkey and self.stop_hotkey.registered else 'Stop · Esc')
        label(self.model_options,self.keys)
        self.details=tk.Frame(panel,bg=bg)
        self.details.pack(fill='x')
        self.detail=tk.Text(self.details,width=1,wrap='word',font=font,bg=bg,fg=ink,bd=0,highlightthickness=0)
        self.detail.pack(fill='x',pady=8)
        self.actions=tk.Frame(self.details,bg=bg)
        self.actions.pack(fill='x')
        self.guide_btn=button(self.actions,'Highlight',self.mark,mint)
        self.resume_btn=button(self.actions,'Next step',self.resume,mint)
        self.approve_btn=button(self.actions,'Approve',self.approve,bg,mint)
        self.share_btn=button(self.actions,'Send reviewed screen',self.send_screen,bg,mint)
        self.output_button=button(self.actions,'Open folder',self.open_workflow_output,mint)
        self.project_button=button(self.actions,'Open project',self.open_orrery,mint)
        self.preview_caption=tk.Label(self.details,bg=bg,fg=mint,font=('Segoe UI',9))
        stage=tk.Frame(self.details,height=min(210,root.winfo_screenheight()//4),bg=bg)
        stage.pack_propagate(False)
        self.preview=tk.Label(stage,bg=bg,fg=ink)
        self.preview.pack(fill='both',expand=True)
        stage.bind('<Configure>',self.resize_preview)
        self.update_route()
        self.update_status()
        self.status.trace_add('write',self.update_status)
        self.busy(False)
        self.animate()

    def animate(self):
        import math
        now=time.monotonic()
        speaking=self.speaker and self.speaker.is_alive()
        if speaking and not self.active(): self.phase.set('Speaking')
        elif self.phase.get()=='Speaking': self.busy(False)
        live=self.active() or speaking
        if not hasattr(self,'bands'):
            self.bands=[self.wave.create_line(4+i*4,14,4+i*4,18,width=2.7,capstyle='round',
                        fill=color) for i,color in enumerate(('#70efd1','#69e0db','#72d1ee',
                        '#79bdfa','#979eff','#b496ff','#cea8ff'))]
            self.energy=0
        self.energy+=((1 if live else 0)-self.energy)*.18
        for i,line in enumerate(self.bands):
            envelope=1-abs(3-i)*.19
            pulse=.5+.5*math.sin(now*(9 if speaking else 6)-i*.95)
            h=2+envelope*(3+math.sin(now*2-i*.55)+self.energy*(1+8*pulse))
            self.wave.coords(line,4+i*4,16-h,4+i*4,16+h)
        self.animation=self.root.after(32 if live or self.energy>.03 else 95,self.animate)

    def drag_start(self,event):
        self.offset=event.x_root-self.root.winfo_x(),event.y_root-self.root.winfo_y()

    def drag_move(self,event):
        self.root.geometry(f'+{max(0,event.x_root-self.offset[0])}+{max(0,event.y_root-self.offset[1])}')

    def expand(self):
        self.panel.pack(fill='x',pady=(5,0))
        self.toggle.configure(text='Hide')
        self.root.update_idletasks()
        y=max(0,min(self.root.winfo_y(),self.root.winfo_screenheight()-self.root.winfo_reqheight()-52))
        x=max(0,min(self.root.winfo_x(),self.root.winfo_screenwidth()-self.root.winfo_reqwidth()))
        self.root.geometry(f'+{x}+{y}')

    def toggle_panel(self):
        if self.panel.winfo_manager():
            self.panel.pack_forget()
            self.toggle.configure(text='Chat')
        else:
            self.expand()
            self.text.focus_force()

    def read_reply(self):
        if self.active(): return
        self.silence.set()
        cancel=self.silence=threading.Event()
        text=self.status.get()
        if self.proposal and self.proposal.action and self.proposal.action.kind=='open':
            text=f'Open {self.proposal.action.app}? Please confirm.'
        def play():
            try: self.voice_engine.speak(text,cancel.is_set)
            except DiveError as exc:
                if not cancel.is_set(): self.events.put_nowait((cancel,'speech_error',str(exc),None))
        self.speaker=threading.Thread(target=play,daemon=True)
        self.speaker.start()

    def memory_changed(self):
        if not self.history.get(): self.dialogue.clear()

    def forget(self):
        self.stop()
        self.dialogue.clear()
        self.context_request=None
        self.status.set('Conversation memory cleared.')

    def end_conversation(self):
        self.conversing=False
        self.fragment=''
        if self.resume_job:
            self.root.after_cancel(self.resume_job)
            self.resume_job=None

    def dismiss_marker(self):
        if self.marker and self.marker.winfo_exists():
            self.marker.destroy()
        self.marker=None

    def mark(self):
        p=self.proposal
        if self.active() or not p or not p.frame: return
        self.dismiss_marker()
        self.busy(True)
        self.status.set('Switch to the reviewed window for a temporary highlight.')
        def verify():
            if self.backend.target()!=p.target: raise DiveError('Return to the reviewed window.')
            current=self.backend.capture(encode=False)
            if self.backend.target()!=p.target or not session.same_window(p.frame,current) or current.digest!=p.frame.digest:
                raise DiveError('Screen changed. Send again.')
            return p
        self.hide_then(verify,'mark',p.target)

    def resume(self):
        if self.active() or not self.queue_steps: return
        self.prepare_text(' then '.join(self.queue_steps))

    def continue_voice(self):
        self.resume_job=None
        if not self.conversing or self.active() or self.closed: return
        if not isinstance(self.voice_engine,LocalVoice) and self.speaker and self.speaker.is_alive():
            self.resume_job=self.root.after(100,self.continue_voice)
        else:
            self.voice(followup=True)

    def prepare_shortcut(self, event):
        self.prepare()
        return 'break'

    def toggle_model_options(self):
        if self.model_options.winfo_manager():
            self.model_options.pack_forget()
        else:
            self.model_options.pack(fill='x',before=self.details)
            self.expand()

    def change_mode(self):
        self.stop()
        self.update_route()

    def update_route(self):
        if is_local_vision(self.provider):
            self.route.set('Manual tools' if self.tools_mode.get() else 'Qwen  ·  On device  ·  Screen access by consent')
        elif not self.provider or not self.api.get():
            self.route.set('Local commands · '+('Whisper + Kokoro' if isinstance(self.voice_engine,LocalVoice) else ('Whisper HTTP' if self.whisper else 'Windows speech' if sys.platform=='win32' else 'Keyboard')))
        else:
            self.route.set(f'Model enabled · {self.provider.cfg.model}')

    def update_status(self, *_):
        message = self.status.get()
        self.detail.configure(state='normal', height=min(5, max(2, message.count('\n') + 1 + len(message)//39)))
        self.detail.delete('1.0', 'end')
        self.detail.insert('1.0', message)
        self.detail.configure(state='disabled')
        if hasattr(self,'animation'): self.expand()

    def update_usage(self):
        if not self.provider: return
        usage = self.provider.usage
        label = f'{usage.calls} HTTP model call' + ('' if usage.calls == 1 else 's')
        if usage.input_tokens or usage.output_tokens:
            label += f'   ·   {usage.input_tokens:,} in / {usage.output_tokens:,} out'
        cost = self.provider.estimated_known_usd()
        if cost is not None:
            label += f'   ·   ${cost:.4f} estimated'
        self.usage.set(label)
    def active(self): return self.worker is not None or self.timer is not None
    def update_task(self,working):
        goal=self.desktop_session.last
        self.continue_btn.pack_forget()
        count=len(goal.history) if goal else 0
        for index,segment in enumerate(self.segments):
            color='#66ebcd' if index<count else '#91a6ff' if goal and index==count and working else '#343c50'
            self.meter.itemconfigure(segment,fill=color)
        if not goal:
            self.trace.set('Ready · No desktop task')
            return
        calls=goal.engine.provider.usage.calls-goal.calls_at_start
        self.trace.set(f'{count}/8 inputs   ·   {calls} calls   ·   {goal.replans} replans   ·   {time.monotonic()-goal.started:.1f}s')
        if (not working and goal.target and not goal.finished and not goal.reference and
                not (self.proposal and self.proposal.action) and count<8 and time.monotonic()<goal.deadline):
            self.continue_btn.pack(side='left')

    def busy(self, flag):
        self.update_task(flag)
        state = 'disabled' if flag else 'normal'
        self.plan_btn.config(state=state)
        self.guide_btn.pack_forget()
        self.resume_btn.pack_forget()
        if not flag and self.proposal and self.proposal.frame and self.proposal.action and self.proposal.action.kind in ('click','point') and sys.platform=='win32':
            self.guide_btn.pack(side='left')
        if not flag and self.progress and self.queue_steps:
            self.resume_btn.pack(side='left')
        self.voice_btn.config(state='normal' if not flag and (self.whisper or sys.platform=='win32') else 'disabled')
        if not flag and self.proposal and self.proposal.action:
            self.approve_btn.pack(side='right')
        else:
            self.approve_btn.pack_forget()
        self.approve_btn.config(state='normal' if not flag and self.proposal and self.proposal.action else 'disabled',
                                text='Approve workflow' if self.proposal and self.proposal.workflow else 'Approve one action')
        self.share_btn.config(state='normal' if not flag and self.staged else 'disabled')
        if not flag and self.staged:
            self.share_btn.pack(side='right', padx=6)
        else:
            self.share_btn.pack_forget()
        if flag:
            self.phase.set('Working')
        elif self.staged or self.live_staged:
            self.phase.set('Review')
        elif self.proposal and self.proposal.action:
            self.phase.set('Approve?')
        elif self.workflow_result or self.blender_result:
            self.phase.set('Done')
        else:
            self.phase.set('OpenDive')
        if self.live_button:
            self.live_button.config(state=state,
                                    text='Talk live' if self.live_staged else 'Live')
    def clear(self):
        self.dismiss_marker()
        self.proposal = None
        self.staged = None
        self.preview_data = None
        self.preview.master.pack_forget()
        self.preview_caption.pack_forget()
        self.preview.configure(image='', text='')
        self.preview.image = None
        self.preview_caption.configure(text='')
        self.share_btn.config(state='disabled')
        self.share_btn.pack_forget()
        self.blender_result = None
        self.project_button.pack_forget()
        self.workflow_result = None
        self.output_button.pack_forget()
        self.live_staged = None
        if self.live_button:
            self.live_button.config(text='Live')

    def live_scope_changed(self):
        if self.live_staged:
            self.stop()
            self.status.set('Screen review cleared. Start a new Gemini Live turn to continue.')

    def prepare_text(self, text):
        self.text.delete('1.0', 'end')
        self.text.insert('1.0', text)
        self.prepare()

    def open_workflow_output(self):
        if self.active(): return
        if self.workflow_result:
            path = self.workflow_result.path
        elif self.blender_result:
            path = self.blender_result.folder
        else:
            return
        folder = path if path.is_dir() else path.parent
        try:
            if sys.platform == 'win32':
                os.startfile(str(folder))
            else:
                subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', str(folder)])
        except OSError:
            self.status.set(f'Could not open the output folder for {path}')

    def open_orrery(self):
        if self.active(): return
        from .blender_job import open_blender_project, open_project

        try:
            if self.blender_result:
                open_project(self.blender_result)
            elif self.workflow_result and self.workflow_result.path.is_dir():
                folder = self.workflow_result.path
                project = folder / 'scene.blend'
                if not project.is_file():
                    project = folder / 'edited.blend'
                if project.is_file():
                    open_blender_project(project, getattr(self.backend, 'blender', None))
        except DiveError as error:
            self.status.set(str(error))

    def show_workflow(self, result):
        self.workflow_result = result
        path = result.path
        self.output_button.pack(side='left', padx=(6, 0))
        if path.is_dir():
            if any((path / name).is_file() for name in ('scene.blend', 'edited.blend')):
                self.project_button.pack(side='left', padx=(6, 0))
            hero = path / 'hero.png'
            try:
                with Image.open(hero) as image:
                    self.show_image(image, caption='Blender output · Hero render')
            except OSError:
                self.preview.configure(text='\n'.join(
                    name for name in ('edited.blend', 'mesh.glb', 'inspection.json') if (path / name).is_file()))
                self.preview_caption.configure(text='Deliverables')
        else:
            try:
                self.preview.configure(text=path.read_text(encoding='utf-8-sig'), wraplength=500)
                self.preview_caption.configure(text='Verified text')
            except (OSError, UnicodeError):
                self.preview_caption.configure(text=path.name)
        self.preview_caption.pack()
        self.preview.master.pack(fill='x')
        self.status.set(result.message)
    def launch(self, fn, tag):
        token=self.seq
        def job():
            try:
                if self.keyboard_stop.is_set(): raise DiveError('Cancelled')
                self.events.put_nowait((token,tag,fn(),None))
            except Exception as e: self.events.put_nowait((token,tag,None,str(e) if isinstance(e,DiveError) else 'Operation failed'))
        self.worker_kind = tag
        self.worker=threading.Thread(target=job,daemon=True); self.worker.start()
    def hide_then(self, fn, tag, target=None):
        self.root.withdraw()
        wait_for_target = sys.platform == 'win32' and target is not None
        deadline = time.monotonic() + 1.5
        target_since = None
        def start():
            nonlocal target_since
            if wait_for_target:
                now = time.monotonic()
                if self.backend.target() == target:
                    target_since = now if target_since is None else target_since
                else:
                    target_since = None
                if now < deadline and (target_since is None or now - target_since < 0.125):
                    self.timer = self.root.after(25, start)
                    return
            self.timer=None; self.launch(fn,tag)
        self.timer=self.root.after(25 if wait_for_target else 1500,start)
    def show_frame(self, frame, action=None):
        with Image.open(io.BytesIO(frame.payload)) as image:
            self.show_image(image, action, caption='Foreground screenshot · Review before continuing')

    def show_image(self, im, action=None, *, caption='Blender output · Hero render'):
        self.preview_caption.pack()
        self.preview.master.pack(fill="x")
        self.expand()
        self.preview_data = (im.convert('RGB'), action)
        self.preview_caption.configure(text=caption)
        self.resize_preview()

    def resize_preview(self, event=None):
        if self.preview_data is None:
            return
        source, action = self.preview_data
        stage = self.preview.master
        width = stage.winfo_width()
        height = stage.winfo_height()
        if width < 20 or height < 20:
            return
        im = source.copy()
        im.thumbnail((width - 12, height - 12), Image.Resampling.LANCZOS)
        if action and action.x is not None:
            x=round(action.x*(im.width-1)/1000); y=round(action.y*(im.height-1)/1000)
            draw = ImageDraw.Draw(im)
            draw.ellipse((x-11, y-11, x+11, y+11), outline='#112127', width=5)
            draw.ellipse((x-10, y-10, x+10, y+10), outline='#66edce', width=3)
        self.preview.image = ImageTk.PhotoImage(im)
        self.preview.configure(image=self.preview.image, text='')
    def inspect_window(self):
        seq=self.seq
        original=self.goal.goal
        listen=self.barge_in.get() and isinstance(self.voice_engine,LocalVoice)
        quick=self.quick_point.get()
        scope=(' The local microphone listens for corrections while planning.' if listen else '')
        if quick: scope+=' Allow a named pointer-only move without a second prompt. Clicks still require approval.'
        if not messagebox.askyesno('Work in one window?',
                f'Use local Qwen for “{original}”? Switch to the intended window. '
                'OpenDive will inspect that window after each approved input. '
                'Anything covering it can be visible. Stop ends the task.'+scope,parent=self.root):
            self.goal=None
            self.busy(False)
            return
        if seq!=self.seq or self.keyboard_stop.is_set(): return
        if listen: self.goal.listen=self.voice_engine.listen
        self.goal.auto_point=quick
        self.desktop_session.remember(self.goal)
        self.busy(True)
        self.phase.set('Looking')
        self.status.set('Switch to the target window. Local inspection starts in 1.5 seconds.')
        goal=self.goal
        def start_goal():
            windows=getattr(self.backend,'windows',None)
            stamp=windows.last_input() if windows and goal.auto_point else None
            p=goal.start()
            if (goal.auto_point and goal.show_only and goal.label and p.action and
                    p.action.kind=='point' and not goal.history and windows and
                    stamp==windows.last_input()):
                return goal.advance(p)
            return p
        self.hide_then(start_goal,'plan')
        return
    def prepare(self, *, spoken=False):
        if self.active(): return
        if not spoken: self.end_conversation()
        self.progress=None
        self.queue_steps=[]
        self.context_request=None
        self.silence.set()
        self.goal=None
        self.from_voice = spoken
        self.engine.cancel(); self.seq+=1; self.clear()
        self.busy(False)
        seq=self.seq
        text=self.text.get('1.0','end-1c').strip(); cloud=self.api.get(); screen=self.screen.get()
        if not text: self.status.set('Enter a request.'); return
        if is_local_vision(self.provider) and not self.tools_mode.get():
            try:
                goal=self.desktop_session.begin(self.engine,text,lambda:seq!=self.seq or self.keyboard_stop.is_set())
            except DiveError as error:
                self.status.set(str(error))
                return
            self.goal=goal
            self.text.delete('1.0','end')
            self.busy(True)
            self.phase.set('Thinking')
            self.status.set('You  ·  '+text)
            self.launch(lambda:self.engine.plan(text,cloud=True,task=goal,cancelled=goal.cancelled),'intent')
            return
        if text.casefold().startswith('plan ') and cloud and self.provider:
            self.end_conversation()
            if not messagebox.askyesno('Draft navigation steps?',
                    f'Send this text only to {self.provider.cfg.url()} for a draft? You can edit before preparing.',
                    parent=self.root): return
            if seq!=self.seq or self.keyboard_stop.is_set(): return
            self.busy(True)
            self.status.set('Drafting steps…')
            self.launch(lambda:session.outline(self.provider,text[5:]),'outline')
            return
        try:
            original=text
            opening=split_request(text)
            remainder=opening[1] if opening else ''
            if remainder and sys.platform=='win32' and not local(original):
                if not is_local_vision(self.provider):
                    raise DiveError('For a combined launch and desktop request, select local Qwen in Voice & models.')
                self.desktop_session.clear()
                self.goal=self.desktop_session.begin(self.engine,remainder,lambda:seq!=self.seq or self.keyboard_stop.is_set())
                text='open '+('notepad' if opening[0]=='editor' else opening[0])
            self.queue_steps=session.steps(text)
            text=self.queue_steps[0]
            command=local(text)
            label=query(text)
        except DiveError as e: self.status.set(str(e)); return
        is_local=bool(command or label)
        if is_local and not self.goal:
            self.desktop_session.clear()
        workflow_cloud = not is_local and self.workflow_cloud.get()
        if not is_local and (not cloud or not self.provider):
            self.end_conversation()
            self.status.set('Choose a model under Options → Voice & models, or switch off manual tools for local Qwen.')
            self.busy(False)
            return
        needs_frame=bool(label or (command and command.needs_frame) or (not is_local and screen and not workflow_cloud))
        if needs_frame and not is_local and not self.provider.cfg.vision:
            self.status.set('Selected provider is text-only. Disable screen sharing.'); return
        context=''
        if not is_local and not needs_frame and not workflow_cloud and self.history.get():
            context=self.dialogue.context()
            self.context_request=text
        local_chat=(self.conversing and self.provider and
                    self.provider.cfg.url()=='http://127.0.0.1:18765/v1/chat/completions' and
                    not needs_frame and not workflow_cloud)
        sharing=' Includes recent conversation text.' if context else ''
        if not is_local and not needs_frame and not local_chat and not messagebox.askyesno(
            'Send request?', f'Send your request to {self.provider.cfg.url()}? This request sends text only.{sharing}',
            parent=self.root,
        ):
            return
        if seq != self.seq or self.keyboard_stop.is_set(): return
        self.busy(True); self.status.set('Switch to the intended window now. Capture in 1.5 seconds.' if needs_frame else 'Preparing…')
        def task():
            if seq!=self.seq or self.keyboard_stop.is_set(): raise DiveError('Cancelled')
            target=self.backend.target() if needs_frame else None
            if label and getattr(self.backend,'max_edge',1280) < 1280:
                frame = self.backend.capture(max_edge=1280)
            else:
                frame = self.backend.capture() if needs_frame else None
            if frame and (not target or self.backend.target()!=target): raise DiveError('Window changed during capture')
            if needs_frame and not is_local: return (text,frame,target)
            return self.engine.plan(text,frame=frame,target=target,cloud=cloud,workflow_cloud=workflow_cloud,context=context,
                                    cancelled=lambda:seq!=self.seq or self.keyboard_stop.is_set())
        if needs_frame: self.hide_then(task,'share' if not is_local else 'plan')
        else: self.launch(task,'plan')
    def send_screen(self):
        if self.active() or not self.staged: return
        staged=self.staged
        text,frame,target=staged
        token=self.seq
        if not messagebox.askyesno('Share this exact screenshot?',
                                   f'Send your request and the reviewed screenshot to {self.provider.cfg.url()}?',
                                   parent=self.root):
            return
        if token != self.seq or self.staged is not staged or self.keyboard_stop.is_set(): return
        self.staged=None; self.busy(True)
        self.status.set('Requesting model. Stop discards any pending result.')
        self.route.set(f'Sending screenshot · {self.provider.cfg.model}')
        self.launch(lambda:self.engine.plan(text,frame=frame,target=target,cloud=True,
                                           cancelled=lambda:token!=self.seq or self.keyboard_stop.is_set()),'plan')
    def approve(self):
        self.silence.set()
        if self.active() or not self.proposal or not self.proposal.action: return
        self.dismiss_marker()
        self.end_conversation()
        p=self.proposal
        token=self.seq
        if p.workflow is not None:
            if not messagebox.askyesno('Approve local workflow?', p.message, parent=self.root): return
            if token != self.seq or self.keyboard_stop.is_set(): return
            self.clear(); self.busy(True)
            self.status.set('Running the local workflow and checking its output…')
            self.launch(lambda:self.engine.approve(p),'workflow'); return
        if p.action.kind == 'blender':
            if not messagebox.askyesno('Create Blender project?', p.message, parent=self.root): return
            if token != self.seq or self.keyboard_stop.is_set(): return
            self.clear(); self.busy(True)
            self.status.set('Building the Blender project and rendering two views…')
            self.launch(lambda:self.engine.approve(p),'blender'); return
        if p.action.kind=='open':
            goal=self.goal if self.goal and not self.goal.launch_only else None
            if goal: goal.listen=None
            note=(f' Then use local Qwen to inspect its foreground window for “{goal.goal}”. '
                  'Each input requires approval. Content covering the window may be visible.') if goal else ''
            if goal and self.barge_in.get() and isinstance(self.voice_engine,LocalVoice):
                goal.listen=self.voice_engine.listen
                note+=' The microphone listens for corrections during local planning.'
            if not messagebox.askyesno('Open application?', f'Open {p.action.app} locally?'+note, parent=self.root): return
            if token != self.seq or self.keyboard_stop.is_set(): return
            self.clear()
            self.busy(True)
            def open_and_continue():
                self.engine.approve(p)
                if goal:
                    if token!=self.seq or self.keyboard_stop.is_set(): raise DiveError('Cancelled')
                    from .applications import confirm_window
                    return goal.start(expected_process=confirm_window(p.action.app,goal.cancelled))
            self.root.withdraw()
            self.launch(open_and_continue,'plan' if goal else 'action')
            return
        commands=tuple(self.queue_steps)
        auto=(len(commands)>1 and self.automatic.get() and
              all((a:=local(cmd)) and a.kind in ('scroll','point') for cmd in commands))
        review='Run these steps in order: '+ ' → '.join(commands) if auto else describe_action(p.action)
        if self.goal:
            review=f'Goal: {self.goal.goal}\n{p.message}\nProposed input: {review}'
        if not messagebox.askyesno(
            'Approve desktop action?',
            f'{review}\n\nSwitch to the reviewed window after confirming. OpenDive checks it again before acting.',
            parent=self.root,
        ): return
        if token != self.seq or self.keyboard_stop.is_set(): return
        self.clear()
        self.busy(True)
        if self.goal:
            goal=self.goal
            self.hide_then(lambda:goal.advance(p),'plan',p.target)
        elif len(commands)>1:
            self.hide_then(lambda:session.execute_steps(self.engine,p,commands,auto,
                           lambda:token!=self.seq or self.keyboard_stop.is_set()),'sequence',p.target)
        else:
            self.hide_then(lambda:self.engine.approve(p),'action',p.target)
    def voice(self,followup=False):
        if self.active(): return
        if not followup:
            initial=self.seq
            self.end_conversation()
            self.silence.set()
            if self.continuous.get():
                if not messagebox.askyesno('Start conversation?',
                        'The microphone reopens after replies. With local Kokoro, speech can interrupt playback. '
                        'Use headphones. When enabled, local Qwen receives text turns automatically. '
                        'Stop ends the session.',parent=self.root): return
                if self.closed or self.seq!=initial or self.keyboard_stop.is_set(): return
                self.conversing=True
        self.progress=None
        self.queue_steps=[]
        self.engine.cancel(); self.seq+=1; self.clear(); self.busy(True)
        self.route.set('Local microphone')
        self.phase.set('Listening')
        if not followup:
            self.panel.pack_forget()
            self.toggle.configure(text='Chat')
        token=self.seq
        interrupt=self.silence.set if followup and isinstance(self.voice_engine,LocalVoice) else None
        def task():
            cancelled=lambda:token!=self.seq or self.keyboard_stop.is_set()
            if interrupt: return self.voice_engine.listen(cancelled,on_voice=interrupt)
            if not self.whisper: return self.voice_engine.listen(cancelled)
            audio=record(5,cancelled=cancelled)
            if cancelled(): raise DiveError('Cancelled')
            return transcribe(audio,self.whisper)
        self.launch(task,'voice')
    def start_live(self):
        if self.active() or not self.live:
            return
        self.desktop_session.clear()
        self.goal=None
        self.end_conversation()
        self.queue_steps=[]
        self.progress=None
        self.silence.set()
        staged = self.live_staged if self.live_window.get() else None
        self.engine.cancel(); self.seq += 1
        token = self.seq

        def cancelled():
            return token != self.seq or self.keyboard_stop.is_set()

        if self.live_window.get() and staged is None:
            self.clear()
            self.status.set('Switch to the window you want to review for Gemini Live.')
            self.busy(True)

            def preview():
                target = self.backend.target()
                frame = self.backend.capture(max_edge=768)
                if cancelled() or not target or self.backend.target() != target:
                    raise DiveError('The foreground window changed during review.')
                return frame, target

            self.hide_then(preview, 'live_review')
            return

        scope = ('Gemini also receives frames from the reviewed window while it remains in focus. '
                 'Anything covering that window may be visible in its capture.'
                 if staged else 'Your screen stays local.')
        if not messagebox.askyesno('Start Gemini Live?', f'Send up to 8 seconds of microphone audio to Google? {scope}',
                                   parent=self.root):
            self.busy(False)
            return
        if cancelled():
            return
        self.clear()
        self.from_voice=False
        self.status.set('Connecting to Gemini Live…')
        self.route.set('Gemini Live · Mic + screen' if staged else 'Gemini Live · Mic')
        self.busy(True)

        def phase(message):
            if staged and message.startswith('Speak now') and sys.platform == 'win32':
                import winsound
                winsound.MessageBeep()
            self.events.put_nowait((token, 'live_status', message, None))

        def live_frame():
            reviewed, target = staged
            if self.backend.target() != target:
                raise DiveError('Gemini Live stopped when the reviewed window lost focus.')
            current = self.backend.capture(max_edge=768)
            if (self.backend.target() != target or current.origin != reviewed.origin
                    or current.size != reviewed.size or current.display_size != reviewed.display_size):
                raise DiveError('Gemini Live stopped because the reviewed window moved or changed.')
            return current.mime, current.payload

        def talk():
            if staged and self.backend.target() != staged[1]:
                raise DiveError('Switch back to the reviewed window before talking.')
            result = self.live.talk(window_frame=live_frame if staged else None,
                                    cancelled=cancelled, on_phase=phase)
            proposal = self.engine.plan(result.orrery.command(), cancelled=cancelled) if result.orrery else None
            return result, proposal

        if staged:
            self.hide_then(talk, 'live_turn', staged[1])
        else:
            self.launch(talk, 'live_turn')
    def stop(self):
        self.desktop_session.clear()
        self.goal=None
        self.end_conversation()
        self.queue_steps=[]
        self.progress=None
        self.context_request=None
        self.silence.set()
        self.seq+=1; self.engine.cancel(); self.clear()
        if self.timer is not None: self.root.after_cancel(self.timer); self.timer=None; self.root.deiconify()
        if self.worker_kind == 'blender':
            self.status.set('Stopping Blender and discarding incomplete output…')
        elif self.worker_kind == 'workflow':
            self.status.set('Stopping the workflow…')
        elif self.worker_kind == 'live_turn':
            self.status.set('Stopping Gemini Live…')
        else:
            self.status.set('Stopped. Pending results discarded.')
        if not self.active():
            self.update_route()
        self.busy(self.active())
    def stop_from_keyboard(self):
        self.engine.cancel()
        self.keyboard_stop.set()
    def poll(self):
        self.poll_id = None
        if self.closed: return
        if self.keyboard_stop.is_set():
            self.keyboard_stop.clear()
            self.stop()
        try:
            while True:
                seq,tag,result,error=self.events.get_nowait()
                if tag == 'speech_error':
                    if seq is self.silence and not seq.is_set(): self.status.set(result)
                    continue
                if tag == 'live_status':
                    if seq == self.seq: self.status.set(result)
                    continue
                self.worker=None; self.worker_kind=None; self.root.deiconify()
                self.update_route()
                self.update_usage()
                if seq!=self.seq:
                    if tag == 'blender': self.status.set('Blender job stopped.')
                    if tag == 'workflow':
                        self.status.set(result.message if result else 'Workflow stopped.')
                    if tag == 'live_turn': self.status.set('Gemini Live stopped.')
                    self.busy(False); continue
                if error:
                    if tag=='intent' and self.goal and not self.text.get('1.0','end-1c').strip():
                        self.text.insert('1.0',self.goal.goal)
                    self.end_conversation()
                    self.status.set(error)
                    if self.goal and self.goal.interrupted and self.goal.correction:
                        said=self.goal.correction
                        mode='cancel' if re.match(r'^(?:stop|cancel|never mind|hold on)\b',said.strip(),re.I) else 'ready'
                        if mode=='cancel':
                            self.stop()
                            continue
                        self.expand()
                        self.text.delete('1.0','end')
                        self.text.insert('1.0',said)
                        self.status.set('Interrupted. Edit the correction or choose Send. No new input approved.')
                elif tag=='outline':
                    self.text.delete('1.0','end')
                    self.text.insert('1.0',result)
                    self.status.set('Draft only. Review each step, edit and select Send.\n'+result)
                elif tag=='mark':
                    self.marker=highlight(self.root,result.frame,result.action)
                    self.status.set('Target marked for 2.5 seconds. No input sent.')
                elif tag=='sequence':
                    self.progress=result
                    self.queue_steps=self.queue_steps[result.completed:]
                    suffix=' Next: '+self.queue_steps[0] if self.queue_steps else ''
                    self.status.set(result.message+suffix)
                elif tag=='share':
                    text,frame,target=result; self.show_frame(frame); self.staged=result
                    self.status.set('Review captured image (scaled preview). Click Send reviewed screen to transmit, or Stop to discard.')
                elif tag in ('plan','intent'):
                    if tag=='intent':
                        self.goal.previous=None
                        if self.goal.needs_window:
                            self.goal.needs_window=False
                            self.inspect_window()
                            continue
                        self.desktop_session.record(self.goal.goal,result.message)
                        if not self.goal.finished or not self.desktop_session.last or not self.desktop_session.last.target:
                            self.desktop_session.remember(self.goal)
                        if self.goal.launch_only: self.goal.finished=True
                    self.proposal=result
                    detail = describe_action(result.action) if result.action and not result.workflow else ''
                    self.status.set(f'Awaiting approval. {detail}' if detail else result.message)
                    if self.goal and result.action:
                        self.status.set('Goal · '+self.goal.goal+'\n'+result.message+'\n'+self.status.get())
                    if tag=='plan' and self.goal and not result.action:
                        self.desktop_session.record(self.goal.goal,result.message)
                    if not result.action: self.goal=None
                    if len(self.queue_steps)>1:
                        self.status.set(self.status.get()+'\nSequence: '+' → '.join(self.queue_steps))
                    if self.context_request and not result.action and not result.frame and self.history.get():
                        self.dialogue.remember(self.context_request,result.message)
                    self.context_request=None
                    if result.frame: self.show_frame(result.frame,result.action)
                elif tag == 'live_review':
                    frame, _ = result
                    self.live_staged = result
                    self.show_frame(frame)
                    self.status.set('Review this window, then select Talk live.')
                elif tag == 'live_turn':
                    reply, proposal = result
                    self.proposal = proposal
                    if proposal:
                        self.text.delete('1.0','end')
                        self.text.insert('1.0', reply.orrery.command())
                    self.status.set(proposal.message if proposal else (reply.text or 'Gemini Live finished.'))
                elif tag=='blender':
                    self.blender_result = result
                    with Image.open(result.hero) as image:
                        self.show_image(image)
                    self.project_button.pack(side='left', padx=8)
                    self.output_button.pack(side='left', padx=(6, 0))
                    self.status.set(f'Project and two renders saved in {result.folder}')
                elif tag == 'workflow':
                    self.show_workflow(result)
                elif tag=='action': self.status.set('Input sent. Check the active window.')
                elif tag=='voice':
                    if self.fragment:
                        result=self.fragment+' '+result
                        self.fragment=''
                    if is_local_vision(self.provider) and not self.tools_mode.get():
                        mode='cancel' if re.match(r'^(?:stop|cancel|never mind|hold on)\b',result.strip(),re.I) else 'ready'
                    else:
                        mode,result=session.repair(result)
                    if mode=='cancel':
                        self.stop()
                        continue
                    self.text.delete('1.0','end')
                    self.text.insert('1.0',result)
                    self.expand()
                    if mode=='unfinished' and self.conversing and len(result)<500:
                        self.fragment=result
                        self.status.set('Listening for the rest of your request…')
                        self.busy(False)
                        self.resume_job=self.root.after(100,self.continue_voice)
                        continue
                    if mode!='ready':
                        self.end_conversation()
                        self.status.set('Paused. Check or finish the transcript before preparing.')
                        self.busy(False)
                        continue
                    self.prepare(spoken=True)
                    continue
                self.busy(False)
                if not error and self.from_voice and self.read_aloud.get() and tag in ('intent','plan','action'):
                    self.read_reply()
                if not error and self.conversing and tag in ('plan','intent') and not result.action and (not result.frame or self.desktop_session.last and self.desktop_session.last.read_only):
                    self.resume_job=self.root.after(180,self.continue_voice)
                elif tag!='voice':
                    self.end_conversation()
                if error:
                    self.phase.set('Try again')
        except queue.Empty: pass
        self.poll_id = self.root.after(50, self.poll)
    def close(self):
        self.stop()
        self.finish_close()
    def finish_close(self):
        if self.closed: return
        if self.worker_kind in ('blender', 'live_turn', 'workflow') and self.worker and self.worker.is_alive():
            self.root.after(75, self.finish_close)
            return
        self.root.after_cancel(self.animation)
        self.closed=True
        if self.poll_id is not None:
            self.root.after_cancel(self.poll_id)
            self.poll_id = None
        if self.stop_hotkey: self.stop_hotkey.close()
        if self.provider and not self.active(): self.provider.close()
        self.root.destroy()
