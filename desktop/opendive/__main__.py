import argparse, json, sys
from pathlib import Path
from .core import DiveError
from .providers import Config, Provider

def main():
    ap=argparse.ArgumentParser(description='OpenDive desktop bridge')
    ap.add_argument('--config',type=Path,help='Nonsecret JSON provider configuration')
    audio=ap.add_mutually_exclusive_group()
    audio.add_argument('--local-voice',type=Path,help='Local Whisper Small and Kokoro model directory')
    audio.add_argument('--whisper',help='Explicit local Whisper HTTP inference endpoint')
    ap.add_argument('--gemini-live', action='store_true', help='Enable Gemini Live voice controls')
    ap.add_argument('--gemini-live-model', default='gemini-4-live', help='Gemini Live model name')
    ap.add_argument('--blender', type=Path, help='Path to the local Blender executable')
    ap.add_argument('--blender-output', type=Path, help='Directory for completed Blender projects')
    ap.add_argument('--notes-output', type=Path, help='Directory for verified Windows Notepad files')
    ap.add_argument('--max-edge',type=int,help='Override the configured maximum image edge (default 1280)')
    ap.add_argument('--image-profile',choices=['adaptive','fast'],default='adaptive',help='adaptive minimizes encoded bytes; fast skips secondary PNG encoding')
    args=ap.parse_args()
    try:
        provider=None
        if args.config:
            with args.config.open('rb') as f: data=f.read(16385)
            if len(data)>16384: raise DiveError('Config too large')
            provider=Provider(Config(**json.loads(data)))
        from .native import Desktop
        from .gemini_live import GeminiLive
        from .ui import App
        import tkinter as tk
        max_edge = args.max_edge
        if max_edge is None:
            max_edge = (provider.cfg.capture_max_edge if provider else None) or 1280
        if not 320<=max_edge<=1920: raise DiveError('max-edge must be 320–1920')
        desktop = Desktop(max_edge, args.image_profile, blender=args.blender, blender_output=args.blender_output,
                          notes_output=args.notes_output)
        live = GeminiLive(args.gemini_live_model) if args.gemini_live else None
        voice_engine=None
        if args.local_voice:
            from .local_voice import LocalVoice
            voice_engine=LocalVoice(args.local_voice)
        root=tk.Tk()
        App(root,desktop,provider,args.whisper,live=live,voice_engine=voice_engine)
        root.mainloop()
    except (DiveError,OSError,ValueError,TypeError) as e:
        print('OpenDive: '+(str(e) if isinstance(e,DiveError) else 'Invalid configuration or unavailable desktop'),file=sys.stderr); return 1
    return 0
if __name__=='__main__': raise SystemExit(main())
