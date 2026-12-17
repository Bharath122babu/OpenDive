"""Run the packaged Blender scene builder in an isolated output directory."""

from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from PIL import Image

from .core import DiveError
from .orrery import Orrery
from .workflows import WorkflowResult, fingerprint


ASSET_PROGRAM = Path(__file__).with_name('blender_assets') / 'build_orrery.py'
MESH_PROGRAM = ASSET_PROGRAM.with_name('rename_mesh.py')
PROFILES = {'preview': (640, 480, 12), 'studio': (1440, 1080, 32)}


@dataclass(frozen=True)
class BlenderResult:
    folder: Path
    executable: Path

    @property
    def project(self):
        return self.folder / 'Tidelock.blend'

    @property
    def hero(self):
        return self.folder / 'hero.png'


def find_blender(explicit=None):
    if explicit is not None:
        path = Path(explicit).expanduser().resolve()
        if not path.is_file():
            raise DiveError('The specified Blender executable was not found.')
        return path
    command = shutil.which('blender')
    if command:
        return Path(command).resolve()
    if sys.platform == 'win32':
        roots = [Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Blender Foundation']
        if os.environ.get('LOCALAPPDATA'):
            roots.append(Path(os.environ['LOCALAPPDATA']) / 'OpenDive' / 'tools')
        for root in roots:
            def version(directory):
                import re
                return tuple(map(int, re.findall(r'\d+', directory.name)[:3]))
            directories = sorted(root.glob('[Bb]lender*'), key=version, reverse=True)
            for directory in directories:
                executable = directory / 'blender.exe'
                if executable.is_file():
                    return executable
    if sys.platform == 'darwin':
        executable = Path('/Applications/Blender.app/Contents/MacOS/Blender')
        if executable.is_file():
            return executable
    raise DiveError('Blender is required. Install Blender or start OpenDive with --blender PATH.')


def run_blender(blender, script, stage, arguments, *, cancelled, deadline, phase, keep_log=None):
    if cancelled():
        raise DiveError('Cancelled before starting Blender.')
    args = [str(blender), '--background', '--factory-startup', '--disable-autoexec',
            '--python-exit-code', '1', '--python', str(script), '--', str(stage), *arguments]
    log_path = stage / (keep_log or f'{phase}.log')
    with log_path.open('wb') as log:
        with subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as process:
            while process.poll() is None:
                if cancelled() or time.monotonic() > deadline:
                    process.kill()
                    raise DiveError('Blender job cancelled or timed out. No project was published.')
                time.sleep(0.05)
    if process.returncode:
        lines = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
        details = next((line for line in reversed(lines)
                        if 'Error:' in line and not line.startswith('Error: script failed')), '')
        raise DiveError(f'Blender could not {phase}. {details[:350]}'.strip())
    if keep_log is None:
        log_path.unlink()


def build_orrery(spec, *, executable=None, output=None, profile='studio', cancelled=lambda: False):
    if not isinstance(spec, Orrery) or profile not in PROFILES:
        raise DiveError('Invalid orrery parameters or render profile.')
    blender = find_blender(executable)
    root = Path(output or Path.home() / 'Documents' / 'OpenDive' / 'Blender').expanduser().resolve()
    if cancelled():
        raise DiveError('Cancelled before starting Blender.')
    started = time.monotonic()
    try:
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.opendive-orrery-', dir=root) as work:
            stage = Path(work)
            brief = {'orrery': asdict(spec), 'render': PROFILES[profile]}
            (stage / 'brief.json').write_text(json.dumps(brief, indent=2), encoding='utf-8')
            run_blender(blender, ASSET_PROGRAM, stage, [], cancelled=cancelled, deadline=started + 300,
                        phase='build the orrery', keep_log='blender.log')
            if cancelled():
                raise DiveError('Cancelled before publishing the Blender project.')
            report_path = stage / 'inspection.json'
            checks = json.loads(report_path.read_text(encoding='utf-8'))
            if not checks['checks'] or not all(checks['checks'].values()) or not (stage / 'Tidelock.blend').is_file():
                raise DiveError('The Blender project did not pass inspection.')
            for name in ('hero.png', 'reverse.png'):
                with Image.open(stage / name) as image:
                    image.verify()
                with Image.open(stage / name) as image:
                    if image.size != PROFILES[profile][:2] or image.convert('L').getextrema()[1] < 40:
                        raise DiveError('Blender returned an invalid render.')
            suffix = stage.name.rsplit('-', 1)[1]
            target = root / f'Tidelock-{spec.palette}-{spec.seed:04d}-{suffix}'
            if target.exists():
                raise DiveError('The output name already exists.')
            checks['job_seconds'] = round(time.monotonic() - started, 3)
            report_path.write_text(json.dumps(checks, indent=2) + '\n', encoding='utf-8')
            if cancelled():
                raise DiveError('Cancelled before publishing the Blender project.')
            stage.rename(target)
            return BlenderResult(target, blender)
    except (OSError, ValueError, KeyError) as error:
        raise DiveError(f'Blender output could not be published. {error}') from error


def rename_mesh_and_export(reviewed, *, executable=None, cancelled=lambda: False):
    blender = find_blender(executable)
    spec = reviewed.spec
    root = reviewed.path
    started = time.monotonic()
    try:
        source = Path(spec.source)
        if fingerprint(source, cancelled) != reviewed.source_digest:
            raise DiveError('The source Blender file changed after review. Prepare the workflow again.')
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.opendive-mesh-', dir=root) as work:
            stage = Path(work)
            brief = stage / 'brief.json'
            brief.write_text(json.dumps(asdict(spec)), encoding='utf-8')
            for step, phase in (('edit', 'edit the approved mesh'), ('verify', 'verify the saved mesh')):
                run_blender(blender, MESH_PROGRAM, stage, [step], cancelled=cancelled, deadline=started + 120,
                            phase=phase)
            inspection = stage / 'inspection.json'
            result = json.loads(inspection.read_text(encoding='utf-8'))
            checks = result['checks']
            if (set(checks) != {'name', 'scene', 'geometry', 'glb'} or not all(checks.values())
                    or not all((stage / name).is_file() for name in ('edited.blend', 'mesh.glb'))):
                raise DiveError('The Blender deliverables did not pass inspection.')
            if fingerprint(source, cancelled) != reviewed.source_digest:
                raise DiveError('The source Blender file changed during the workflow. No files were published.')
            result['source_sha256'] = reviewed.source_digest
            result['job_seconds'] = round(time.monotonic() - started, 3)
            inspection.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
            brief.unlink()
            (stage / 'expected.json').unlink()
            target = root / f'Mesh-export-{stage.name.rsplit("-", 1)[1]}'
            if target.exists() or cancelled():
                raise DiveError('Could not publish the verified Blender files.')
            stage.rename(target)
        return WorkflowResult(target, f'Verified Blender copy and GLB saved in {target}')
    except (OSError, ValueError, KeyError) as error:
        raise DiveError(f'Could not publish the Blender files. {error}') from error


def open_project(result):
    open_blender_project(result.project, result.executable)


def open_blender_project(project, executable=None):
    try:
        subprocess.Popen([str(find_blender(executable)), '--disable-autoexec', str(project)],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as error:
        raise DiveError('Blender could not open the generated project.') from error
