"""Windows launcher for the local models in this folder. Server exits with the UI."""
from pathlib import Path
import json
from contextlib import contextmanager
import os, secrets
import socket
import subprocess
import sys
import time
from urllib.request import build_opener, ProxyHandler

desktop = Path(__file__).resolve().parents[1]
base = Path(os.environ.get('OPENDIVE_MODELS', Path.home()/'.opendive'/'models')).resolve()
sys.path.insert(0, str(desktop))
config = desktop / 'config/qwen-local.json'

@contextmanager
def server():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',18765))
    cmd = [str(base/'llama/llama-server.exe'),
           '-m',str(base/'Qwen3VL-4B-Instruct-Q4_K_M.gguf'),
           '--mmproj',str(base/'mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf'),
           '--alias','opendive-qwen','--host','127.0.0.1','--port','18765',
           '--device','Vulkan0','-ngl','99','-c','4096','-np','1','--no-ui']
    key = secrets.token_urlsafe(32)
    os.environ['OPENDIVE_LLAMA_LOCAL_KEY'] = key
    with (base/'server.log').open('w') as log:
        proc = subprocess.Popen(cmd, cwd=base, stdout=log, stderr=log,
                                env={**os.environ, 'LLAMA_API_KEY':key},
                                creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            opener = build_opener(ProxyHandler({}))
            for _ in range(120):
                if proc.poll() is not None:
                    raise RuntimeError('Local server stopped. Check server.log.')
                try:
                    with opener.open('http://127.0.0.1:18765/health',timeout=1) as reply:
                        if json.load(reply).get('status') == 'ok':
                            break
                except OSError:
                    time.sleep(.5)
            else:
                raise RuntimeError('Local server timed out.')
            yield
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)

def main():
    from opendive.__main__ import main as app
    with server():
        sys.argv = ['opendive','--config',str(config),'--local-voice',str(base)]
        return app()

if __name__=='__main__':
    sys.exit(main())
