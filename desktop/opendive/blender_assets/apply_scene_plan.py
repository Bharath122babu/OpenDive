"""Execute a validated assembly plan with Blender's local geometry operators."""

import json
import math
from pathlib import Path
import runpy
import sys

import bpy
from mathutils import Vector


def surface(name, values):
    r, g, b, metal, glow = values
    material = bpy.data.materials.new(name)
    material.diffuse_color = (r, g, b, 1)
    material.use_nodes = True
    shader = material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = material.diffuse_color
    shader.inputs['Metallic'].default_value = metal
    shader.inputs['Roughness'].default_value = 0.29 + 0.12 * (1 - metal)
    shader.inputs['Emission Color'].default_value = material.diffuse_color
    shader.inputs['Emission Strength'].default_value = 4 * glow
    return material


def source_objects(path, source_names):
    if not source_names:
        return {}
    with bpy.data.libraries.load(str(path), link=False) as (available, selected):
        if source_names - set(available.objects):
            raise ValueError('One or more referenced source meshes are missing.')
        selected.objects = sorted(source_names)
    sources = dict(zip(sorted(source_names), selected.objects))
    if any(obj is None or obj.type != 'MESH' for obj in sources.values()):
        raise ValueError('All reused source objects must be meshes.')
    return sources


def create_part(part, materials, sources):
    name, kind, material, position, size, rotation = part[:6]
    thickness = min(size)
    if kind.startswith('source:'):
        original = sources[kind[7:]]
        obj = bpy.data.objects.new(name, original.data.copy())
        bpy.context.collection.objects.link(obj)
        obj['opendive_source'] = kind[7:]
    else:
        operators = {
            'box': bpy.ops.mesh.primitive_cube_add,
            'beam': bpy.ops.mesh.primitive_cube_add,
            'sphere': lambda: bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20),
            'cylinder': lambda: bpy.ops.mesh.primitive_cylinder_add(vertices=48),
            'cone': lambda: bpy.ops.mesh.primitive_cone_add(vertices=48),
            'ring': lambda: bpy.ops.mesh.primitive_torus_add(
                major_segments=64, minor_segments=12, major_radius=0.86, minor_radius=0.14),
        }
        operators[kind]()
        obj = bpy.context.object
        obj.name = name
    obj.data.materials.clear()
    obj.data.materials.append(materials[material])
    for poly in obj.data.polygons:
        poly.material_index = 0
    bpy.context.view_layer.update()
    if min(obj.dimensions) <= 0:
        raise ValueError(f'The mesh for {name} has a zero-sized axis.')
    obj.dimensions = size
    if not kind.startswith('source:'):
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if kind in ('box', 'beam', 'cone', 'cylinder'):
            bevel = obj.modifiers.new('Machined edges', 'BEVEL')
            bevel.width = thickness * 0.07
            bevel.segments = 3
            obj.modifiers.new('Weighted corner normals', 'WEIGHTED_NORMAL')
        if kind in ('sphere', 'ring'):
            for poly in obj.data.polygons:
                poly.use_smooth = True
    obj.location = position
    obj.rotation_euler = tuple(map(math.radians, rotation))
    if len(part) == 7:
        for frame, location, angles in part[6]:
            obj.location = location
            obj.rotation_euler = tuple(map(math.radians, angles))
            obj.keyframe_insert(data_path='location', frame=frame)
            obj.keyframe_insert(data_path='rotation_euler', frame=frame)
    obj['opendive_part'] = True
    return obj


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def camera(name, view):
    eye, target, scale = view
    data = bpy.data.cameras.new(name)
    data.type = 'ORTHO'
    data.ortho_scale = scale
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = eye
    aim(obj, target)
    return obj


def studio(plan):
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new('Assembly studio world')
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get('Background')
    background.inputs['Color'].default_value = (0.10, 0.16, 0.24, 1)
    background.inputs['Strength'].default_value = 0.37
    eye, center, scale = plan['views'][0]
    x, y, z = center
    for name, offset, energy, color in (
        ('Warm key', (-0.5, -0.5, 0.9), 1050, (1, 0.83, 0.67)),
        ('Cool rim', (0.6, 0.4, 0.8), 1650, (0.43, 0.69, 1)),
        ('Soft fill', (0.55, -0.65, 0.37), 480, (0.70, 0.83, 1)),
    ):
        data = bpy.data.lights.new(name, 'AREA')
        data.energy = energy * (scale / 10) ** 2
        data.color = color
        data.shape = 'DISK'
        data.size = scale * 0.55
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        obj.location = Vector(center) + Vector(offset) * scale
        aim(obj, center)
    bpy.ops.mesh.primitive_plane_add(size=160, location=(x, y, -0.08))
    floor = bpy.context.object
    floor.name = 'Studio floor'
    floor.data.materials.append(surface('Studio slate', (0.038, 0.052, 0.075, 0.31, 0)))
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 14
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = (768, 512)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.fps = 24
    scene.view_settings.view_transform = 'AgX'
    return scene


def main():
    stage_arg, *source = sys.argv[sys.argv.index('--') + 1:]
    stage = Path(stage_arg)
    plan = json.loads((stage / 'plan.json').read_text(encoding='utf-8'))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    source_names = {part[1][7:] for part in plan['parts'] if part[1].startswith('source:')}
    sources = source_objects(source[0] if source else None, source_names)
    materials = {name: surface(name, values) for name, values in plan['materials'].items()}
    objects = [create_part(part, materials, sources) for part in plan['parts']]
    scene = studio(plan)
    views = [camera('Hero camera', plan['views'][0]), camera('Detail camera', plan['views'][1])]
    scene.camera = views[0]
    scene.frame_end = 96
    scene.frame_set(plan['frame'])
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
                area.spaces.active.overlay.show_overlays = False
                area.spaces.active.shading.color_type = 'MATERIAL'
    scene.render.filepath = '//hero.png'
    bpy.ops.wm.save_as_mainfile(filepath=str(stage / 'scene.blend'))
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    if bpy.ops.export_scene.gltf(filepath=str(stage / 'asset.glb'), export_format='GLB', use_selection=True,
                                 export_apply=True, export_current_frame=True, export_animations=False) != {'FINISHED'}:
        raise ValueError('The planned assembly could not be exported to GLB.')
    select_device = runpy.run_path(str(Path(__file__).with_name('build_orrery.py')))['select_device']
    select_device(scene)
    for view, filename in zip(views, ('hero.png', 'detail.png')):
        scene.camera = view
        scene.render.filepath = str(stage / filename)
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    main()
