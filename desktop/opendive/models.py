"""Optional Windows x64 model installer. Accept only the pinned artifact digests."""
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
import zipfile
import requests

DEFAULT = Path(os.environ.get('OPENDIVE_MODELS', Path.home()/'.opendive'/'models')).resolve()


def install(root=DEFAULT, *, progress=print, cancelled=lambda:False):
    manifest=json.loads(Path(__file__).with_name('local-models.json').read_text())
    def blocks(reader):
        while not cancelled():
            block=reader.read(1024*1024)
            if not block: return
            yield block
        raise InterruptedError()
    for name,info in manifest.items():
        dest=root/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        progress('Checking '+name)
        digest=sha256()
        if dest.exists():
            with dest.open('rb') as reader:
                for block in blocks(reader): digest.update(block)
            if digest.hexdigest()!=info['sha256']:
                raise ValueError('Existing file failed verification: '+name)
            continue
        progress('Downloading '+name)
        digest=sha256()
        with NamedTemporaryFile(dir=dest.parent,delete=False) as tmp:
            path=Path(tmp.name)
        try:
            with requests.get(info['url'],stream=True,timeout=(10,60)) as response, path.open('wb') as writer:
                response.raise_for_status()
                for block in blocks(response.raw):
                    digest.update(block)
                    writer.write(block)
                    progress(f'{name} · {writer.tell()//1048576} MiB')
            if digest.hexdigest()!=info['sha256']:
                raise ValueError('Download failed verification: '+name)
            if dest.exists(): raise FileExistsError(name)
            path.rename(dest)
        finally:
            path.unlink(missing_ok=True)
    if not (root/'llama').exists():
        with TemporaryDirectory(dir=root) as stage:
            target=Path(stage)/'llama'
            with zipfile.ZipFile(root/'llama.zip') as archive:
                archive.extractall(target)
            if not (target/'llama-server.exe').is_file():
                raise ValueError('Unexpected server archive')
            target.rename(root/'llama')
    if not (root/'llama'/'llama-server.exe').is_file():
        raise ValueError('Check existing llama directory.')
    progress('Model files verified and ready.')


if __name__=='__main__':
    install()
