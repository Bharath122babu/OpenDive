"""In-memory dialogue, speech repairs, and bounded, verifiable desktop sequences."""
from collections import deque
from dataclasses import dataclass
import json
import re
import time

from .core import DiveError, local, strict_json
from .ocr import query


class Dialogue:
    def __init__(self):
        self.pairs = deque(maxlen=4)

    def remember(self, request, reply):
        self.pairs.append((request[:240], reply[:360]))

    def context(self):
        return json.dumps(list(self.pairs), ensure_ascii=False) if self.pairs else ''

    def clear(self):
        self.pairs.clear()


def repair(text):
    """Never execute a negated, uncertain or incomplete voice command."""
    text = text.strip()
    if re.search(r"\b(stop|cancel|wait|don't|do not|never mind|nevermind|hold on|scratch that)\b", text, re.I):
        return 'cancel', ''
    parts = re.split(r'\b(?:actually|i meant|correction|no[,]?\s+instead)\b', text, flags=re.I)
    last = parts[-1].strip(' ,.-') if len(parts)>1 else text
    if not last or re.search(r'\b(and|then|instead|or|but|before|if|unless|except)\W*$',last,re.I):
        return 'unfinished', text
    if re.search(r'\b(?:unless|except|if|maybe|not|instead)\b', last, re.I):
        return 'review', last
    return 'ready', last


def steps(text):
    # Never split literal dictation or quoted data into commands.
    if text.lower().startswith('type ') or '"' in text:
        return [text]
    parts = re.split(r'\s+(?:and\s+)?then\s+',text,flags=re.I)
    if len(parts)<2:
        return [text]
    if len(parts)>6:
        raise DiveError('Use at most six steps per sequence.')
    commands = [part.strip(' ,.') for part in parts]
    for cmd in commands:
        action = local(cmd)
        if not (query(cmd) or (action and action.kind in ('point','click','scroll','press'))):
            return [text]
    return commands


def same_window(before, after):
    return (before.size,before.origin,before.display_size)==(after.size,after.origin,after.display_size)


def position(frame, action):
    return tuple(o+round(v*(n-1)/1000) for o,v,n in
                 zip(frame.origin,(action.x,action.y),frame.size))


@dataclass
class Progress:
    completed: int
    message: str
    verified: bool


def execute_steps(engine, proposal, commands, automatic, cancelled):
    """Resume only from a fresh review. Never retry an input after uncertain delivery."""
    backend = engine.backend
    target = proposal.target
    count = 0
    def check():
        if cancelled():
            raise DiveError('Stopped')
        if backend.target()!=target:
            raise DiveError('Foreground changed')
    try:
        last_input=getattr(getattr(backend,'windows',None),'last_input',None)
        idle_stamp=None
        for i, command in enumerate(commands):
            check()
            cursor = tuple(backend.gui.position()) if hasattr(backend,'gui') else None
            if i:
                if last_input and last_input()!=idle_stamp:
                    raise DiveError('User input detected')
                if cursor!=expected:
                    raise DiveError('Pointer moved between steps')
                frame = backend.capture()
                check()
                if frame.digest!=after.digest or not same_window(frame,after):
                    raise DiveError('Screen changed between steps')
                proposal = engine.plan(command,frame=frame,target=target,cancelled=cancelled)
            action = proposal.action
            if i and action.kind not in ('scroll','point'):
                raise DiveError('Separate approval required')
            if cursor is not None and tuple(backend.gui.position())!=cursor:
                raise DiveError('Pointer moved')
            if i and last_input and last_input()!=idle_stamp:
                raise DiveError('User input detected')
            engine.approve(proposal)
            idle_stamp=last_input() if last_input else None
            count += 1
            before = proposal.frame
            expected = position(before,action) if action.kind=='point' else cursor
            for attempt in range(12):
                time.sleep(.08)
                check()
                if expected is not None and action.kind!='click' and tuple(backend.gui.position())!=expected:
                    raise DiveError('Pointer moved')
                if last_input and last_input()!=idle_stamp:
                    raise DiveError('User input detected')
                after=backend.capture(encode=False)
                check()
                if not same_window(before,after):
                    raise DiveError('Window moved')
                if action.kind=='point':
                    if expected is None or cursor is None:
                        raise DiveError('Cannot verify pointer')
                    break
                if after.digest!=before.digest:
                    break
            else:
                raise DiveError('No visual change detected')
            if not automatic:
                break
        return Progress(count, f'{count} step(s) sent. Pointer or screen change verified.', True)
    except DiveError as exc:
        return Progress(count, f'Paused after {count} input(s). {exc}. Check the window before continuing.', False)


def outline(provider, goal):
    """Text-only decomposition. Never dispatch an action from a planner response."""
    if not goal.strip() or len(goal)>1500:
        raise DiveError('Describe the steps in 1–1500 characters.')
    instructions = (
        'Convert the user request into an ordered list of 2 to 6 desktop navigation steps. '
        'Respond only with JSON {"steps":["scroll down","find label Help"]}. '
        'Use only scroll up, scroll down, press tab, press left, press right, '
        'press up, press down, find label NAME, click label NAME. Copy labels exactly '
        'from the request. Never invent steps. Return {"steps":[]} if ambiguous or unsafe. '
        'No purchases, transmission, deletion, passwords or security changes.')
    obj=strict_json(provider.ask(instructions,goal))
    if not isinstance(obj,dict) or set(obj)!={'steps'} or not isinstance(obj['steps'],list) or not 2<=len(obj['steps'])<=6:
        raise DiveError('No supported sequence. Try two explicit navigation steps.')
    for step in obj['steps']:
        if not isinstance(step,str) or not step.isprintable() or len(step)>90 or re.search(r'\bthen\b|["]',step,re.I):
            raise DiveError('Invalid step in plan.')
        if re.fullmatch(r'scroll (up|down)|press (left|right|up|down|tab)',step,re.I):
            continue
        label=query(step)
        if not label or label.casefold() not in goal.casefold():
            raise DiveError('Plan contains an unsupported command or unknown label.')
    return ' then '.join(obj['steps'])
