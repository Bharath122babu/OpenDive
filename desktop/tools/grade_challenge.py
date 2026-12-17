"""Reopen benchmark deliverables and grade the brief without reading the scene plan."""

import json
import math
from pathlib import Path
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
from challenge_fixture import signature


def rgba(obj):
    if not obj or not obj.data.materials or not obj.data.materials[0]:
        return [0, 0, 0, 0]
    material = obj.data.materials[0]
    shader = next((node for node in material.node_tree.nodes if node.type == 'BSDF_PRINCIPLED'), None) if material.use_nodes else None
    return [*material.diffuse_color[:3], shader.inputs['Emission Strength'].default_value if shader else 0]


def measures(scene):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    result = {}
    for obj in scene.objects:
        if obj.type != 'MESH' or obj.name == 'Studio floor':
            continue
        evaluated = obj.evaluated_get(depsgraph)
        points = [evaluated.matrix_world @ Vector(point) for point in evaluated.bound_box]
        lower = [min(point[i] for point in points) for i in range(3)]
        upper = [max(point[i] for point in points) for i in range(3)]
        result[obj.name] = {
            'xyz': list(evaluated.matrix_world.translation),
            'rot': list(evaluated.rotation_euler),
            'bounds': [lower, upper],
            'size': [upper[i] - lower[i] for i in range(3)],
            'rgba': rgba(obj),
        }
    return result


def near(x, reference, tolerance):
    return abs(x - reference) <= tolerance


def placement(data, name, reference, tolerance=0.25):
    return name in data and math.dist(data[name]['xyz'], reference) <= tolerance


def prefix(data, name):
    return [part for key, part in data.items() if key.casefold().startswith(name.casefold())]


def follows(frames, names, mid, last, minimum):
    return all(
        all(name in frames[frame] for frame in (1, mid, last))
        and math.dist(frames[1][name]['xyz'], frames[mid][name]['xyz']) >= minimum
        and math.dist(frames[1][name]['xyz'], frames[last][name]['xyz']) <= 0.15
        for name in names
    )


def amber(part):
    r, g, b, glow = part['rgba']
    return r > 0.5 and g > b + 0.08 and glow >= 0.5


def cyan(part):
    r, g, b, glow = part['rgba']
    return min(g, b) > 0.35 and min(g, b) > r + 0.15 and glow >= 0.5


def separates(first, second):
    a, b = first['bounds'], second['bounds']
    return math.sqrt(sum(max(0, a[0][i] - b[1][i], b[0][i] - a[1][i]) ** 2 for i in range(3)))


def intent(case, scene, data, frames, fixture):
    checks = {}
    if case == 'polar-relay':
        references = {
            'Chassis': 'flattened rescue chassis blank', 'Port Nacelle': 'port propulsion nacelle',
            'Starboard Nacelle': 'starboard propulsion nacelle', 'Dish': 'uplink antenna dish',
        }
        provenance = [fixture[role] for role in references.values()]
        reused = []
        for (name, _), original in zip(references.items(), provenance):
            obj = scene.objects.get(name)
            reused.append(obj is not None and obj.get('opendive_source') == original['id']
                          and signature(obj.data) == original['geometry'])
        base = frames[1]
        nacelles = ('Port Nacelle', 'Starboard Nacelle')
        checks['mesh_reuse_chassis_and_dish'] = reused[0] and reused[3]
        checks['mesh_reuse_distinct_nacelles'] = reused[1] and reused[2]
        checks['assembled_layout'] = (placement(base, 'Chassis', (0, 0, 2.4))
                                      and placement(base, nacelles[0], (-3, 0, 2.4))
                                      and placement(base, nacelles[1], (3, 0, 2.4))
                                      and placement(base, 'Dish', (0, 0, 3.6), 0.45))
        checks['nacelles_symmetric_explosion_and_return'] = (
            follows(frames, nacelles, 40, 80, 1)
            and frames[40][nacelles[0]]['xyz'][0] <= -4
            and frames[40][nacelles[1]]['xyz'][0] >= 4
            and near(sum(frames[40][n]['xyz'][0] for n in nacelles), 0, 0.15)
        )
        checks['dish_lifts_and_returns'] = follows(frames, ('Dish',), 40, 80, 0.8) and (
            frames[40]['Dish']['xyz'][2] - frames[1]['Dish']['xyz'][2] >= 0.79)
        checks['deck_struts_and_forward_sensor'] = ('Deck' in data and len(prefix(data, 'Strut')) >= 2
                                                   and 'Sensor' in data and data['Sensor']['xyz'][1] < -0.8)
        markers = [part for part in prefix(data, 'Marker') if amber(part)]
        checks['four_amber_corner_markers'] = len({(p['xyz'][0] > 0, p['xyz'][1] > 0) for p in markers}) == 4
        checks['leftover_stock_excluded'] = all(
            obj.get('opendive_source') not in {entry['id'] for role, entry in fixture.items() if role not in references.values()}
            for obj in scene.objects
        )
        checks['brief_part_count_and_frame'] = len(data) >= 12 and scene.frame_current == 40
    elif case == 'cryogate':
        ring = scene.objects.get('Main Ring')
        checks['main_ring_at_center_with_clear_hole'] = (
            ring is not None and placement(data, 'Main Ring', (0, 0, 3.2))
            and near(data['Main Ring']['size'][0], 5, 0.65) and near(data['Main Ring']['size'][2], 5, 0.65)
            and data['Main Ring']['size'][1] < 0.9
            and min(math.hypot((ring.matrix_world @ v.co).x, (ring.matrix_world @ v.co).z - 3.2)
                    for v in ring.data.vertices) > 1.3
        )
        supports = prefix(data, 'Support')
        checks['bilateral_support_and_platform'] = ('Platform' in data and len(supports) >= 2
            and any(near(part['xyz'][0], -2, 0.3) for part in supports)
            and any(near(part['xyz'][0], 2, 0.3) for part in supports))
        beacons = prefix(data, 'Beacon')
        angles = sorted(math.atan2(p['xyz'][2] - 3.2, p['xyz'][0]) for p in beacons)
        gaps = [(angles[(i + 1) % len(angles)] - a) % math.tau for i, a in enumerate(angles)]
        checks['eight_even_cyan_beacons'] = (len(beacons) == 8 and all(near(gap, math.pi / 4, 0.22) for gap in gaps)
            and all(cyan(p) and 1.6 <= math.hypot(p['xyz'][0], p['xyz'][2] - 3.2) <= 2.8 for p in beacons))
        checks['inner_ring_animates_about_y'] = all('Inner Ring' in frames[i] for i in (1, 37, 73)) and (
            abs(frames[37]['Inner Ring']['rot'][1] - frames[1]['Inner Ring']['rot'][1]) > 0.7
            and abs(frames[73]['Inner Ring']['rot'][1] - frames[37]['Inner Ring']['rot'][1]) > 0.7)
        checks['access_on_both_sides_and_ramp'] = (len(prefix(data, 'Access Pedestal')) >= 2 and 'Ramp' in data
                                                  and data['Ramp']['xyz'][1] < -0.8)
        checks['warm_signal_accents'] = sum(amber(part) for part in data.values()) >= 4
        checks['unobstructed_aperture'] = not any(
            abs(part['xyz'][1]) < 0.75 and math.hypot(part['xyz'][0], part['xyz'][2] - 3.2) < 1.25
            for name, part in data.items() if name not in ('Main Ring', 'Inner Ring')
        )
        checks['brief_part_count_and_frame'] = len(data) >= 20 and scene.frame_current == 37
    else:
        deck = data.get('Deck')
        checks['deck_dimensions_and_elevation'] = bool(deck and placement(data, 'Deck', (0, 0, 1), 0.3)
                                                       and near(deck['size'][0], 10, 0.6) and near(deck['size'][1], 5, 0.5))
        modules = ('West Habitat', 'Central Lab', 'East Airlock')
        checks['three_separated_science_modules'] = all(
            name in data and near(data[name]['xyz'][0], x, 0.5) and data[name]['bounds'][0][2] > 0.95
            for name, x in zip(modules, (-3, 0, 3))
        )
        checks['module_visual_distinction'] = all(name in data for name in modules) and len(
            {tuple(data[name]['rgba'][:3]) for name in modules}) >= 2
        lamps = [part for part in prefix(data, 'Corner Lamp') if amber(part)]
        checks['four_amber_quadrant_lamps'] = len({(p['xyz'][0] > 0, p['xyz'][1] > 0) for p in lamps}) == 4
        mounts = [part for n, part in data.items() if not n.casefold().startswith('corner lamp')]
        checks['corner_lamps_are_mounted'] = len(lamps) >= 4 and all(
            any(separates(lamp, mount) < 0.10 for mount in mounts) for lamp in lamps
        )
        checks['tubes_pylons_and_rear_mast'] = (
            len(prefix(data, 'Connecting Tube')) >= 2 and len(prefix(data, 'Support Pylon')) >= 4
            and 'Comms Mast' in data and data['Comms Mast']['xyz'][1] > 0.6
        )
        checks['survey_pod_travels_and_returns'] = follows(frames, ('Survey Pod',), 48, 96, 3) and (
            frames[1]['Survey Pod']['xyz'][1] < -2.5 and frames[48]['Survey Pod']['xyz'][1] < -2.5)
        checks['brief_part_count_and_frame'] = len(data) >= 22 and scene.frame_current == 48
    return checks


def grade(case, output, fixture, glb):
    bpy.ops.wm.open_mainfile(filepath=str(output / 'scene.blend'), use_scripts=False, load_ui=False)
    scene = bpy.context.scene
    saved_frame = scene.frame_current
    timeline = {1, 37, 40, 48, 73, 80, 96}
    frames = {}
    for frame in timeline:
        scene.frame_set(frame)
        frames[frame] = measures(scene)
    scene.frame_set(saved_frame)
    data = measures(scene)
    checks = intent(case, scene, data, frames, fixture)
    cameras = [obj for obj in scene.objects if obj.type == 'CAMERA']
    coverage = []
    for camera in cameras:
        visible = [world_to_camera_view(scene, camera, Vector(part['xyz'])) for part in data.values()]
        coverage.append(sum(0.0 <= p.x <= 1 and 0.0 <= p.y <= 1 and p.z > 0 for p in visible) / max(1, len(data)))
    checks['two_framed_cameras'] = len(coverage) == 2 and all(value >= 0.92 for value in coverage)
    hero = scene.objects.get('Hero camera')
    depsgraph = bpy.context.evaluated_depsgraph_get()
    projected = []
    if hero is not None:
        for name in data:
            obj = scene.objects[name].evaluated_get(depsgraph)
            projected.extend(world_to_camera_view(scene, hero, obj.matrix_world @ Vector(point))
                             for point in obj.bound_box)
    checks['hero_contains_full_geometry'] = bool(projected) and all(
        0.018 <= point.x <= 0.982 and 0.018 <= point.y <= 0.982 and point.z > 0 for point in projected
    )
    checks['editable_meshes'] = len(data) >= 12 and all(len(scene.objects[name].data.vertices) >= 8 for name in data)
    observations = {}
    if projected:
        observations['hero_x_range'] = [round(bound(point.x for point in projected), 3) for bound in (min, max)]
        observations['hero_y_range'] = [round(bound(point.y for point in projected), 3) for bound in (min, max)]
    if case == 'nereid-lab':
        observations['survey_pod_xyz_at_frames_1_48_96'] = [
            frames[f].get('Survey Pod', {}).get('xyz') for f in (1, 48, 96)]
    if case == 'cryogate':
        observations['ramp_and_pedestal_names'] = [
            name for name in data if any(word in name.casefold() for word in ('ramp', 'access', 'pedestal'))]
        observations['inner_ring_y_rotation_at_1_37_73'] = [
            round(math.degrees(frames[f]['Inner Ring']['rot'][1]), 1) if 'Inner Ring' in frames[f] else None
            for f in (1, 37, 73)]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb))
    imported = measures(bpy.context.scene)
    checks['glb_names_and_visible_extent'] = set(imported) == set(data) and all(
        math.dist(imported[name]['xyz'], part['xyz']) < 0.01
        and math.dist(imported[name]['size'], part['size']) < 0.3 for name, part in data.items()
    )
    return {'checks': checks, 'saved_frame': saved_frame, 'editable_meshes': len(data),
            'camera_coverage': coverage, 'observations': observations}


if __name__ == '__main__':
    folder, case, oracle, *override = sys.argv[sys.argv.index('--') + 1:]
    directory = Path(folder)
    reference = json.loads(Path(oracle).read_text()) if oracle else {}
    glb = Path(override[0]) if override else directory / 'asset.glb'
    report = grade(case, directory, reference, glb)
    filename = f'negative-{glb.stem}-grade.json' if override else 'grade.json'
    (directory / filename).write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
