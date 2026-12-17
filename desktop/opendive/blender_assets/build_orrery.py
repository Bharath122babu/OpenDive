"""Build Tidelock, an animated studio-scale orrery, inside Blender."""

import json
import math
from pathlib import Path
import random
import sys
import time

import bpy
from mathutils import Vector


TAU = math.tau
CENTER = (0, 0, 2.75)
PALETTES = {
    'aurora': ((0.012, 0.035, 0.12), (0.025, 0.55, 0.37), (0.14, 0.95, 0.66)),
    'ember': ((0.12, 0.012, 0.02), (0.77, 0.12, 0.018), (1.0, 0.30, 0.045)),
    'ice': ((0.035, 0.014, 0.16), (0.15, 0.36, 0.96), (0.30, 0.66, 1.0)),
}


def material(name, color, *, metallic=0, roughness=.35, emission=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    node = mat.node_tree.nodes.get('Principled BSDF')
    node.inputs['Base Color'].default_value = (*color, 1)
    node.inputs['Metallic'].default_value = metallic
    node.inputs['Roughness'].default_value = roughness
    if emission:
        node.inputs['Emission Color'].default_value = (*color, 1)
        node.inputs['Emission Strength'].default_value = emission
    return mat


def globe_material(palette, phase):
    deep, shoal, glow = PALETTES[palette]
    mat = material('Planet / ' + palette, shoal, metallic=.26, roughness=.29)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes.get('Principled BSDF')
    shader.inputs['Coat Weight'].default_value = .37
    coords = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeVectorMath')
    mapping.operation = 'MULTIPLY'
    mapping.inputs[1].default_value = (2.0, 2.0, 5.2)
    links.new(coords.outputs['Generated'], mapping.inputs[0])
    clouds = nodes.new('ShaderNodeTexNoise')
    clouds.noise_dimensions = '4D'
    clouds.inputs['W'].default_value = phase
    clouds.inputs['Scale'].default_value = 2.65
    clouds.inputs['Detail'].default_value = 7
    clouds.inputs['Roughness'].default_value = .68
    clouds.inputs['Distortion'].default_value = 1.35
    links.new(mapping.outputs['Vector'], clouds.inputs['Vector'])
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = .28
    ramp.color_ramp.elements[0].color = (*deep, 1)
    ramp.color_ramp.elements[1].position = .78
    ramp.color_ramp.elements[1].color = (*glow, 1)
    ramp.color_ramp.elements.new(.47).color = (.008, .012, .03, 1)
    ramp.color_ramp.elements.new(.60).color = (*shoal, 1)
    links.new(clouds.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], shader.inputs['Base Color'])
    links.new(ramp.outputs['Color'], shader.inputs['Emission Color'])
    shader.inputs['Emission Strength'].default_value = .26
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .24
    bump.inputs['Distance'].default_value = .08
    links.new(clouds.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], shader.inputs['Normal'])
    return mat


def group(name):
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    return collection


def attach(obj, name, collection, mat=None):
    obj.name = name
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    collection.objects.link(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def mesh_obj(name, vertices, faces, collection, mat):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    mesh.materials.append(mat)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    return obj


def arcs(name, radius, thickness, intervals, collection, mat):
    vertices, faces = [], []
    sides = 10
    for start, arc in intervals:
        closed = math.isclose(arc, TAU)
        segments = max(4, round(144 * arc / TAU))
        offset = len(vertices)
        for i in range(segments if closed else segments + 1):
            angle = start + arc * i / segments
            for j in range(sides):
                section = TAU * j / sides
                radial = radius + thickness * math.cos(section)
                vertices.append((radial * math.cos(angle), radial * math.sin(angle),
                                 thickness * math.sin(section)))
        for i in range(segments):
            following = (i + 1) % segments if closed else i + 1
            for j in range(sides):
                next_side = (j + 1) % sides
                faces.append((offset + i*sides+j, offset + following*sides+j,
                              offset + following*sides+next_side, offset + i*sides+next_side))
        if not closed:
            faces.append(tuple(offset + j for j in reversed(range(sides))))
            faces.append(tuple(offset + segments*sides + j for j in range(sides)))
    return mesh_obj(name, vertices, faces, collection, mat)


def cylinder(name, radius, height, position, collection, mat, bevel=.025, vertices=96):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=height, location=position)
    obj = attach(bpy.context.object, name, collection, mat)
    for face in obj.data.polygons:
        face.use_smooth = len(face.vertices) == 4
    if bevel:
        modifier = obj.modifiers.new('Machined edges', 'BEVEL')
        modifier.width, modifier.segments = bevel, 3
    return obj


def block(name, position, dimensions, collection, mat, bevel=.03):
    bpy.ops.mesh.primitive_cube_add(size=1, location=position)
    obj = attach(bpy.context.object, name, collection, mat)
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    modifier = obj.modifiers.new('Rounded corners', 'BEVEL')
    modifier.width, modifier.segments = bevel, 3
    return obj


def sphere(name, radius, position, collection, mat, segments=48, rings=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings,
                                         radius=radius, location=position)
    obj = attach(bpy.context.object, name, collection, mat)
    for face in obj.data.polygons:
        face.use_smooth = True
    return obj


def face_camera(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def camera(name, position, point, size, collection):
    lens = bpy.data.cameras.new(name)
    lens.type, lens.ortho_scale = 'ORTHO', size
    obj = bpy.data.objects.new(name, lens)
    collection.objects.link(obj)
    obj.location = position
    face_camera(obj, point)
    return obj


def light(name, position, power, color, size, collection):
    lamp = bpy.data.lights.new(name, 'AREA')
    lamp.energy, lamp.color, lamp.shape, lamp.size = power, color, 'DISK', size
    obj = bpy.data.objects.new(name, lamp)
    collection.objects.link(obj)
    obj.location = position
    face_camera(obj, (0, 0, 2.0))


def engrave(name, words, position, size, mat, collection):
    curve = bpy.data.curves.new(name, 'FONT')
    curve.body, curve.align_x, curve.align_y = words, 'CENTER', 'CENTER'
    curve.size, curve.extrude, curve.space_character = size, .001, 1.18
    obj = bpy.data.objects.new(name, curve)
    collection.objects.link(obj)
    obj.location = position
    obj.rotation_euler.x = math.pi / 2
    curve.materials.append(mat)


def pedestal(collection, brass, graphite, black, neon):
    cylinder('Pedestal / isolation foot', 1.42, .20, (0, 0, .12), collection, black, .06)
    cylinder('Pedestal / brass reveal', 1.40, .035, (0, 0, .225), collection, brass, .005)
    cylinder('Pedestal / machined housing', 1.33, .28, (0, 0, .37), collection, graphite, .065)
    cylinder('Pedestal / upper plate', 1.35, .07, (0, 0, .535), collection, brass, .015)
    cylinder('Pedestal / field emitter', .84, .12, (0, 0, .625), collection, black)
    emitter = arcs('Pedestal / emitter light', .74, .015, [(0, TAU)], collection, neon)
    emitter.location.z = .69
    for i in range(32):
        angle = TAU * i / 32
        rib = block(f'Vent {i+1:02}', (1.336*math.cos(angle), 1.336*math.sin(angle), .38),
                    (.106, .038, .125), collection, black, .012)
        rib.rotation_euler.z = angle + math.pi / 2
    block('Identification plate', (0, -1.32, .36), (1.18, .10, .24), collection, black, .045)
    engrave('Inlaid wordmark', 'TIDELOCK', (0, -1.378, .405), .135, brass, collection)
    engrave('Inlaid legend', 'EXOPLANET OBSERVATORY', (0, -1.38, .308), .037, neon, collection)


def assemble(spec):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = 'Tidelock | Exoplanet observatory'
    studio = group('01 Studio')
    base = group('02 Pedestal')
    contents = group('03 Planet and moons')
    orbits = group('04 Orbital assembly')
    detail = group('05 Calibration lights')

    rng = random.Random(spec['seed'])
    brass = material('Satin champagne bronze', (.54, .28, .105), metallic=.83, roughness=.26)
    graphite = material('Graphite ceramic', (.049, .065, .082), metallic=.42, roughness=.33)
    black = material('Black anodized aluminum', (.018, .024, .032), metallic=.74, roughness=.31)
    silver = material('Titanium', (.58, .65, .72), metallic=.82, roughness=.26)
    neon = material('Signal / ' + spec['palette'], PALETTES[spec['palette']][2], emission=3.1)
    amber = material('Amber indicators', (1.0, .26, .045), emission=1.9)
    floor = material('Charcoal studio cyclorama', (.025, .035, .051), metallic=.14, roughness=.24)
    pedestal(base, brass, graphite, black, neon)

    sphere('Planet', .885, CENTER, contents, globe_material(spec['palette'], rng.uniform(0, 20)), 128, 64)
    for index in range(spec['rings']):
        radius = 1.18 + index * .205
        parent = bpy.data.objects.new(f'Gimbal {index+1:02}', None)
        orbits.objects.link(parent)
        parent.location = CENTER
        phase = math.radians(index*47 + rng.uniform(-9, 9))
        lean = math.radians(spec['tilt'] + index*5) * (-1 if index % 2 else 1)
        for frame, offset in [(1, 0), (73, math.pi / 2), (145, math.pi)]:
            parent.rotation_euler = (lean, math.radians(index*11), phase + offset * (-1 if index % 2 else 1))
            parent.keyframe_insert(data_path='rotation_euler', frame=frame, group='Orbital movement')
        ring = arcs(f'Main ring {index+1:02}', radius, .060 if index % 2 == 0 else .042,
                    [(0, TAU)], orbits, brass if index % 2 == 0 else silver)
        ring.parent = parent
        track = arcs(f'Graphite rail {index+1:02}', radius + .071, .017, [(0, TAU)], orbits, black)
        track.parent = parent
        marks = [(angle*TAU/18, .077 if angle % 3 else .14) for angle in range(18)]
        lights = arcs(f'Calibration track {index+1:02}', radius + .095, .011, marks, orbits, neon)
        lights.parent = parent
        satellite = sphere(f'Moon {index+1:02}', .11 + index*.013, (radius, 0, 0), contents,
                           graphite if index % 2 else silver)
        satellite.parent = parent
        collar = arcs(f'Moon collar {index+1:02}', .15 + index*.013, .012, [(0, TAU)], contents, amber)
        collar.parent = satellite

    for i in range(22):
        angle = rng.uniform(0, TAU)
        radius = rng.uniform(1.7, 2.42)
        mote = sphere(f'Calibration bead {i+1:02}', rng.uniform(.012, .025),
                      (radius*math.cos(angle), radius*math.sin(angle), rng.uniform(1.0, 4.3)),
                      detail, neon if i % 4 == 0 else brass, 12, 8)
        mote.visible_shadow = False

    bpy.ops.mesh.primitive_plane_add(size=200)
    attach(bpy.context.object, 'Studio floor', studio, floor)
    hero = camera('01 Hero', (6.5, -10, 5.9), (0, 0, 2.04), 6.85, studio)
    reverse = camera('02 Reverse', (-7, 8, 6.2), (0, 0, 2.1), 7.45, studio)
    light('Warm softbox', (1.0, -4.7, 7.0), 1120, (1.0, .76, .55), 5.0, studio)
    light('Blue rim', (-4.7, 1.5, 4.8), 1420, (.30, .59, 1.0), 3.5, studio)
    light('Top strip', (3.8, 3.2, 6.5), 1130, (.57, .93, 1.0), 3.2, studio)
    light('Lettering fill', (-.5, -4.5, 2.1), 150, (1.0, .90, .77), 2.8, studio)
    scene.world = bpy.data.worlds.new('Night studio')
    scene.world.color = (.08, .08, .08)
    scene.unit_settings.system = 'METRIC'
    scene.render.fps = 24
    scene.frame_start, scene.frame_end = 1, 144
    scene.frame_set(24)
    scene.camera = hero
    return scene, hero, reverse


def configure_renderer(scene, width, height, samples):
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 4
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.view_settings.view_transform = 'AgX'
    scene.use_nodes = True
    nodes = scene.node_tree.nodes
    glare = nodes.new('CompositorNodeGlare')
    glare.glare_type = 'FOG_GLOW'
    glare.quality = 'HIGH'
    scene.node_tree.links.new(nodes.get('Render Layers').outputs['Image'], glare.inputs['Image'])
    scene.node_tree.links.new(glare.outputs['Image'], nodes.get('Composite').inputs['Image'])
    return select_device(scene)


def select_device(scene):
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.refresh_devices()
        devices = [device for device in prefs.devices if device.type == 'OPTIX']
        if devices:
            for device in prefs.devices:
                device.use = device == devices[0]
            scene.cycles.device = 'GPU'
            return devices[0].name
    except (AttributeError, TypeError, RuntimeError):
        pass
    scene.cycles.device = 'CPU'
    return 'CPU'


def main():
    directory = Path(sys.argv[sys.argv.index('--') + 1])
    brief = json.loads((directory / 'brief.json').read_text(encoding='utf-8'))
    started = time.perf_counter()
    scene, hero, reverse = assemble(brief['orrery'])
    device = configure_renderer(scene, *brief['render'])
    prepared = time.perf_counter()
    scene.render.filepath = '//hero.png'
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
                area.spaces.active.overlay.show_overlays = False
                area.spaces.active.shading.color_type = 'MATERIAL'
    project = directory / 'Tidelock.blend'
    # The project remains portable when opened on a machine with a different GPU.
    render_device = scene.cycles.device
    scene.cycles.device = 'CPU'
    bpy.ops.wm.save_as_mainfile(filepath=str(project))
    scene.cycles.device = render_device
    render_times = {}
    for camera_obj, name, frame in [(hero, 'hero', 24), (reverse, 'reverse', 82)]:
        start = time.perf_counter()
        scene.camera = camera_obj
        scene.frame_set(frame)
        scene.render.filepath = str(directory / (name + '.png'))
        try:
            bpy.ops.render.render(write_still=True)
        except RuntimeError:
            if scene.cycles.device != 'GPU':
                raise
            scene.cycles.device = 'CPU'
            device = 'CPU fallback'
            bpy.ops.render.render(write_still=True)
        render_times[name] = round(time.perf_counter() - start, 3)
    sys.path.insert(0, str(Path(__file__).parent))
    from inspect_orrery import inspect_scene
    bpy.ops.wm.open_mainfile(filepath=str(project), load_ui=False, use_scripts=False)
    report = inspect_scene(brief)
    report.update({'device': device, 'build_seconds': round(prepared - started, 3),
                   'render_seconds': render_times, 'blender_seconds': round(time.perf_counter() - started, 3)})
    (directory / 'inspection.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
