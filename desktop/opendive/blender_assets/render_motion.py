"""Render a low-sample MP4 from an existing Tidelock project without saving changes."""

from pathlib import Path
import sys

import bpy


def main():
    output = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
    if output.suffix.lower() != '.mp4' or output.exists():
        raise ValueError('Choose a new .mp4 output path.')
    output.parent.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(Path(__file__).parent))
    from build_orrery import select_device

    scene = bpy.context.scene
    scene.camera = bpy.data.objects['01 Hero']
    scene.render.resolution_x, scene.render.resolution_y = 704, 528
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 8
    scene.render.fps = 12
    scene.frame_step = 2
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'MEDIUM'
    scene.render.use_file_extension = False
    scene.render.filepath = str(output)
    select_device(scene)
    bpy.ops.render.render(animation=True)


if __name__ == '__main__':
    main()
