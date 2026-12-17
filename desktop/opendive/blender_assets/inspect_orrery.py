"""Score an orrery from its saved Blender data against an external brief."""

import json
import math
from pathlib import Path
import random
import sys

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def closed_mesh(obj):
    if obj.type != 'MESH' or len(obj.data.vertices) < 500:
        return False
    mesh = bmesh.new()
    try:
        mesh.from_mesh(obj.data)
        return bool(mesh.edges) and all(edge.is_manifold for edge in mesh.edges)
    finally:
        mesh.free()


def inspect_scene(brief):
    scene = bpy.context.scene
    spec = brief['orrery']
    rings = sorted((obj for obj in scene.objects if obj.name.startswith('Main ring ')), key=lambda obj: obj.name)
    parents = [obj.parent for obj in rings if obj.parent]
    radii = [max(vertex.co.xy.length for vertex in obj.data.vertices) for obj in rings if obj.type == 'MESH']
    planet = scene.objects.get('Planet')
    texture = None
    if planet and planet.type == 'MESH' and planet.data.materials:
        material = planet.data.materials[0]
        if material and material.node_tree:
            texture = next((node for node in material.node_tree.nodes if node.type == 'TEX_NOISE'), None)
    signal = bpy.data.materials.get('Signal / ' + spec['palette'])
    shader = signal.node_tree.nodes.get('Principled BSDF') if signal and signal.node_tree else None
    color = tuple(shader.inputs['Emission Color'].default_value[:3]) if shader else (0, 0, 0)
    peak = {'aurora': 1, 'ember': 0, 'ice': 2}[spec['palette']]
    cameras = [obj for obj in scene.objects if obj.type == 'CAMERA']
    projections = [world_to_camera_view(scene, camera, planet.location) for camera in cameras] if planet else []
    start_frame = scene.frame_current
    scene.frame_set(1)
    transforms = [parent.matrix_world.to_quaternion() for parent in parents]
    tilt = abs(math.degrees(parents[0].rotation_euler.x)) if parents else 0
    scene.frame_set(82)
    moves = [before.rotation_difference(parent.matrix_world.to_quaternion()).angle
             for before, parent in zip(transforms, parents)]
    scene.frame_set(start_frame)
    checks = {
        'correct_ring_count': len(rings) == spec['rings'],
        'closed_editable_ring_meshes': len(radii) == spec['rings'] and all(closed_mesh(obj) for obj in rings),
        'ordered_orbital_radii': bool(radii) and radii[0] > 1.1 and all(
            .16 < second - first < .27 for first, second in zip(radii, radii[1:])),
        'planet_inside_rings': bool(planet and radii and 1.72 <= planet.dimensions.x <= 1.82
                                     and radii[0] > planet.dimensions.x / 2 + .2),
        'requested_tilt': math.isclose(tilt, spec['tilt'], abs_tol=.05),
        'requested_seed': bool(texture and math.isclose(texture.inputs['W'].default_value,
                                                       random.Random(spec['seed']).uniform(0, 20), abs_tol=.001)),
        'all_rings_have_motion': len(moves) == spec['rings'] and all(angle > .5 for angle in moves),
        'matching_signal_palette': bool(shader and color[peak] > max(value for i, value in enumerate(color) if i != peak)
                                       and shader.inputs['Emission Strength'].default_value > 1),
        'two_framed_camera_angles': len(cameras) == 2 and len(projections) == 2 and all(
            .25 <= point.x <= .75 and .25 <= point.y <= .75 for point in projections)
            and (cameras[0].location - cameras[1].location).length > 10,
        'studio_and_identification': sum(obj.type == 'LIGHT' for obj in scene.objects) >= 3
                                     and scene.objects.get('Inlaid wordmark') is not None,
        'six_second_timeline': (scene.frame_end - scene.frame_start + 1) / scene.render.fps == 6,
        'portable_project': not bpy.data.libraries and not any(
            image.source == 'FILE' and not image.packed_file for image in bpy.data.images),
    }
    return {'checks': checks, 'ring_radii': [round(radius, 3) for radius in radii],
            'ring_tilt_degrees': round(tilt, 2), 'mesh_objects': sum(obj.type == 'MESH' for obj in scene.objects),
            'planet_center': list(planet.location) if planet else None, 'blender': bpy.app.version_string}


if __name__ == '__main__':
    expected = Path(sys.argv[sys.argv.index('--') + 1])
    report = inspect_scene(json.loads(expected.read_text(encoding='utf-8')))
    print('OPENDIVE_INSPECTION ' + json.dumps(report, separators=(',', ':')), flush=True)
