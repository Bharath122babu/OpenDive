"""Blender subprocess program for renaming and exporting one existing mesh."""

import json
import math
from pathlib import Path
import struct
import sys

import bpy


def open_project(path):
    status = bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    if status != {'FINISHED'}:
        raise ValueError('Could not open the Blender project.')


def shape(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        points = [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
        if not points or not mesh.loop_triangles:
            raise ValueError('Choose an object with exportable mesh faces.')
        bounds = [[min(point[axis] for point in points) for axis in range(3)],
                  [max(point[axis] for point in points) for axis in range(3)]]
        areas = []
        moments = [[], [], []]
        for triangle in mesh.loop_triangles:
            a, b, c = (points[index] for index in triangle.vertices)
            area = (b - a).cross(c - a).length / 2
            areas.append(area)
            for axis, values in enumerate(moments):
                values.append(area * (a[axis] + b[axis] + c[axis]) / 3)
        return {'triangles': len(mesh.loop_triangles), 'bounds': bounds,
                'surface_area': math.fsum(areas), 'surface_moments': [math.fsum(values) for values in moments]}
    finally:
        evaluated.to_mesh_clear()


def matches_shape(actual, expected):
    def measurements(geometry):
        lower, upper = geometry['bounds']
        return (*lower, *upper, geometry['surface_area'], *geometry['surface_moments'])

    return actual['triangles'] == expected['triangles'] and all(
        math.isclose(a, b, rel_tol=1e-5, abs_tol=1e-5) for a, b in zip(measurements(actual), measurements(expected))
    )


def scene_objects():
    return sorted([obj.name, obj.type] for obj in bpy.context.scene.objects)


def edit(stage, brief):
    open_project(brief['source'])
    layer = bpy.context.view_layer
    obj = layer.objects.get(brief['object_name'])
    if obj is None or obj.type != 'MESH' or obj.library is not None or not obj.visible_get():
        raise ValueError('Choose a visible, editable mesh object in the active view layer.')
    if bpy.data.objects.get(brief['new_name']) is not None:
        raise ValueError('An object with the requested new name already exists.')

    geometry = shape(obj)
    expected_scene = sorted(
        [brief['new_name'] if name == brief['object_name'] else name, kind] for name, kind in scene_objects()
    )
    obj.name = brief['new_name']
    if obj.name != brief['new_name']:
        raise ValueError('Blender could not apply the requested name exactly.')
    expected = {'geometry': geometry, 'scene': expected_scene, 'frame': bpy.context.scene.frame_current}
    (stage / 'expected.json').write_text(json.dumps(expected), encoding='utf-8')
    if bpy.ops.wm.save_as_mainfile(filepath=str(stage / 'edited.blend'), copy=True) != {'FINISHED'}:
        raise ValueError('Could not save the edited Blender copy.')
    for other in layer.objects:
        if other.select_get():
            other.select_set(False)
    obj.select_set(True)
    layer.objects.active = obj
    if list(bpy.context.selected_objects) != [obj]:
        raise ValueError('Could not select the approved mesh for export.')
    if bpy.ops.export_scene.gltf(filepath=str(stage / 'mesh.glb'), export_format='GLB', use_selection=True,
                                 export_apply=True, export_animations=False,
                                 export_current_frame=True) != {'FINISHED'}:
        raise ValueError('Could not export the selected mesh.')


def verify(stage, brief):
    expected = json.loads((stage / 'expected.json').read_text(encoding='utf-8'))
    open_project(stage / 'edited.blend')
    obj = bpy.context.scene.objects.get(brief['new_name'])
    checks = {
        'name': obj is not None and bpy.context.scene.objects.get(brief['object_name']) is None,
        'scene': scene_objects() == expected['scene'] and bpy.context.scene.frame_current == expected['frame'],
        'geometry': obj is not None and obj.type == 'MESH' and matches_shape(shape(obj), expected['geometry']),
    }
    glb = stage / 'mesh.glb'
    with glb.open('rb') as source:
        magic, version, length = struct.unpack('<4sII', source.read(12))
    if magic != b'glTF' or version != 2 or length != glb.stat().st_size:
        raise ValueError('Invalid GLB header.')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    status = bpy.ops.import_scene.gltf(filepath=str(glb))
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
    checks['glb'] = (status == {'FINISHED'} and len(meshes) == 1 and meshes[0].name == brief['new_name']
                     and matches_shape(shape(meshes[0]), expected['geometry']))
    (stage / 'inspection.json').write_text(json.dumps({
        'checks': checks, 'mesh': brief['new_name'], 'frame': expected['frame'], **expected['geometry'],
    }), encoding='utf-8')
    if not all(checks.values()):
        raise ValueError(f'Independent review failed: {checks}')


if __name__ == '__main__':
    stage_arg, action = sys.argv[sys.argv.index('--') + 1:]
    stage = Path(stage_arg)
    request = json.loads((stage / 'brief.json').read_text(encoding='utf-8'))
    if action == 'edit':
        edit(stage, request)
    elif action == 'verify':
        verify(stage, request)
    else:
        raise ValueError('Unknown Blender workflow step.')
