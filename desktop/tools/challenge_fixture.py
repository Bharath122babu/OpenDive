"""Create an unfamiliar, deliberately shuffled parts bin in Blender."""

from hashlib import sha256
import json
from pathlib import Path
import random
import struct
import sys

import bpy


def signature(mesh):
    digest = sha256()
    for vertex in mesh.vertices:
        digest.update(struct.pack('<3f', *vertex.co))
    return digest.hexdigest()


def make(output, seed):
    rng = random.Random(seed)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    items = [
        ('flattened rescue chassis blank', bpy.ops.mesh.primitive_ico_sphere_add, (4.4, 2.4, 0.8)),
        ('port propulsion nacelle', bpy.ops.mesh.primitive_uv_sphere_add, (1.05, 2.0, 0.95)),
        ('starboard propulsion nacelle', lambda **kw: bpy.ops.mesh.primitive_uv_sphere_add(segments=28, **kw), (1.05, 2.0, 0.95)),
        ('uplink antenna dish', lambda **kw: bpy.ops.mesh.primitive_cone_add(radius1=0.25, radius2=1, **kw), (1.45, 1.45, 0.32)),
        ('scrap packing drum', bpy.ops.mesh.primitive_cylinder_add, (0.8, 0.8, 1.1)),
        ('stock transport block', bpy.ops.mesh.primitive_cube_add, (0.8, 1.2, 0.8)),
    ]
    rng.shuffle(items)
    inventory, expected = [], {}
    for i, (role, op, dimensions) in enumerate(items):
        op(location=((i % 3 - 1) * 3.8, (i // 3) * 4 - 2, dimensions[2] / 2))
        obj = bpy.context.object
        obj.name = f'Bin-{rng.randrange(10000, 99999)}'
        obj.dimensions = dimensions
        obj['bin_label'] = role
        signature_value = signature(obj.data)
        inventory.append({'id': obj.name, 'bin_label': role, 'dimensions': dimensions})
        expected[role] = {'id': obj.name, 'geometry': signature_value}
    bpy.ops.wm.save_as_mainfile(filepath=str(output / 'parts-bin.blend'))
    (output / 'inventory.json').write_text(json.dumps(inventory, indent=2), encoding='utf-8')
    (output / 'source_oracle.json').write_text(json.dumps(expected, indent=2), encoding='utf-8')


if __name__ == '__main__':
    folder, seed = sys.argv[sys.argv.index('--') + 1:]
    make(Path(folder), int(seed))
