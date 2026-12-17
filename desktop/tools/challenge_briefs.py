"""Synthetic briefs supplied to the planner. The evaluator lives separately."""

CASES = {
    'polar-relay': '''POLAR RELAY. Rebuild a rescue drone from a disassembled Blender parts bin.
Use the supplied raw meshes for the central chassis, both nacelles and the antenna dish. Keep the
four mesh shapes and use each distinct source once. Call the finished parts Chassis, Port Nacelle,
Starboard Nacelle and Dish. The chassis is centered at (0,0,2.4), about 4.4 by 2.4 by 0.8 m.
The nacelles flank it at x=-3 and +3, at the same y and z, and should be the same size.
Mount the dish above the center, around z=3.6. Add a Deck underneath, two connected Struts,
four amber Marker lights on the deck corners and a distinct front Sensor facing -Y.
Animate both nacelles and the dish. At frame 1 it's assembled. At frame 40 the nacelles each
move outward at least 1.0 m symmetrically and the dish lifts at least 0.8 m. By frame 80
the three return to their frame-1 positions. Save the scene and GLB at frame 40.
Style it as a dark graphite polar prototype with orange enamel panels, titanium mounts
and amber lighting. Make the exploded arrangement legible from both render cameras.
You may add trim and greebles. Keep the subject centered with at least 12 visual parts.
Export everything in the assembly, but exclude the leftover stock meshes.''',
    'cryogate': '''CRYOGATE. Design a reusable sci-fi transit gate as an original editable asset.
Build a vertical, hollow circular Main Ring centered at (0,0,3.2) with a diameter around 5 m.
It stands on a low Platform with two thick, symmetrical Support legs at x=-2 and +2.
Add a slimmer glowing Inner Ring, eight even Beacon modules around the face of the ring,
two Access Pedestals at opposite ends of the platform and a Ramp approaching from -Y.
The eight Beacons must be spaced around the circle in the X/Z plane and glow cyan. Leave the
portal opening empty. Mount at least four small warm accents on the structure, outside the opening.
Animate the Inner Ring turning around the gate's normal (the Y axis) across frames 1 to 73.
Save at frame 37. Use midnight titanium, cyan signals and amber hazard accents, with bevels
and an intentional industrial silhouette. Show the complete gate in a three-quarter hero shot
and reveal the rear structure from a different angle. Include at least 20 editable parts.''',
    'nereid-lab': '''NEREID LAB. Design a modular seabed research outpost as a tabletop production asset.
Build a long elevated Deck centered at (0,0,1), 10 by 5 m. Build three separate occupied-looking
scientific modules centered near x=-3,0,+3 with their floors sitting on the deck. Name them
West Habitat, Central Lab and East Airlock, and give them distinct silhouettes or colors.
Include at least four amber Corner Lamps in different quadrants, two visible Connecting Tubes between
the modules, four Support Pylons under the deck, a tall Comms Mast near the rear, and a deck rail or
frame. Add a small survey vehicle named Survey Pod that parks in front of the deck at frame 1,
travels at least 3 m by frame 48 while staying visible in front of the deck, and returns by frame 96.
Mount all four Corner Lamps on the deck or on physical posts. Save at frame 48.
Use marine teal, porcelain, alloy, warm indicators and a few cyan viewports for a cinematic display.
The layout should read clearly both from a front three-quarter camera and from a higher detail view.
Deliver at least 22 editable components, including the lighting modules and docking details.''',
}

SYSTEM = '''You are the scene planner for OpenDive. Reply with one compact JSON object and no text.
All output must follow exactly this grammar and the user's artistic/engineering brief:
{"materials":{"Titanium":[r,g,b,metallic,emission]}, "parts":[
["Object name","box","Titanium",[x,y,z],[width,depth,height],[rx,ry,rz]],
["Moving object","sphere","Titanium",[x,y,z],[w,d,h],[rx,ry,rz],[[1,[x,y,z],[rx,ry,rz]],[48,[x,y,z],[rx,ry,rz]]]]
], "views":[[[eyeX,eyeY,eyeZ],[atX,atY,atZ],orthographicWidth],[[eyeX,eyeY,eyeZ],[atX,atY,atZ],orthographicWidth]], "frame":40}
Materials are linear color RGB, metallic, emission in [0,1]. Use 4-8 materials.
The third field of EVERY part must exactly match a declared material key such as "Titanium".
Part kinds: box or beam (beveled), sphere, cylinder (local Z axis), cone (point at local +Z),
ring (a torus in the local XY plane, hole normal local Z), or source:EXACT_INVENTORY_NAME if supplied.
Dimensions apply BEFORE XYZ Euler rotation in degrees. Z is up. For vertical circular rings use
size [outerDiameter,outerDiameter,tubeDepth] and rotate 90 degrees about X.
Every objects needs a short unique ASCII name (40 chars max). Use the exact key phrases from the
brief in object names where given, e.g. 'Beacon 01', 'Support 01', or 'Connecting Tube 01'.
Parts sit above a built-in floor at z=-0.08. Cameras and studio lights are created by the renderer.
The main camera must clearly frame the entire visible geometry with room around all edges.
Orthographic width has to fit a 3:2 image. For an asset 10 m across, expect a width around 13-16.
Use distinct eye positions for both views. Keep everything editable. Up to 90 parts; prefer 25-40
carefully placed parts with varied geometry, shadow lines, and deliberate silhouettes.
Do not emit paths, Python, narratives, null placeholders, or comments. Follow the exact brief.
For animated pieces include the actual scene frame and at least two keyframes whenever useful.'''


def _array(items):
    # Detailed array and number constraints are checked locally after generation.
    return {'type': 'array', 'items': items}


def _object(required, **optional):
    return {'type': 'object', 'properties': {**required, **optional},
            'required': list(required), 'additionalProperties': False}


_STRING = {'type': 'string'}
_NUMBER = {'type': 'number'}
_XYZ = _array(_NUMBER)
_FRAME = {'type': 'integer'}
_KEY = _object({'frame': _FRAME, 'position': _XYZ, 'rotation': _XYZ})
_PART = _object({'name': _STRING, 'mesh': _STRING, 'material': _STRING,
                 'position': _XYZ, 'size': _XYZ, 'rotation': _XYZ}, keys=_array(_KEY))
MODEL_SCHEMA = _object({
    'materials': _array(_object({'name': _STRING, 'surface': _array(_NUMBER)})),
    'parts': _array(_PART),
    'views': _array(_object({'eye': _XYZ, 'target': _XYZ, 'width': _NUMBER})),
    'frame': _FRAME,
})
STRUCTURED_SYSTEM = '''Design an original, editable Blender assembly that satisfies the engineering
and artistic requirements. Use the supplied structured output schema. Each surface contains linear RGB,
metallic, and emission in [0,1]. Set each part's material to a declared name. Mesh types are box, beam,
sphere, cylinder (local Z axis), cone (tip local +Z), ring (hole normal local Z), and source:EXACT_ID.
Use exactly five numbers for each material surface and exactly three for position, size, rotation,
camera eye and camera target. Supply exactly two views.
Dimensions apply before rotation. Rotations are XYZ degrees. For an upright ring use X rotation 90;
animate its global Y rotation by changing Y while holding X at 90 and Z at 0. Use keys only for moving
parts and include every requested keyframe, including the end frame. Use exact requested object names
and prefixes, especially Deck, Ramp, Access Pedestal, Connecting Tube, Support Pylon and Corner Lamp.
Z is up, front is negative Y. Plan physical supports and connected parts except for deliberate
exploded animations. At the saved frame the first view must contain all geometry with margin;
the view has 3:2 aspect, with orthographic width measured horizontally. Use two different eye positions.
Aim for an industrial silhouette and real, modeled structure. The renderer provides studio lighting
and a floor. Keep the plan between 20 and 36 parts unless the brief calls for fewer. Return only JSON.'''


def unpack_structured(wire):
    materials = {item['name']: item['surface'] for item in wire['materials']}
    if len(materials) != len(wire['materials']):
        raise ValueError('The plan contains duplicate material names.')
    parts = []
    for item in wire['parts']:
        part = [item[key] for key in ('name', 'mesh', 'material', 'position', 'size', 'rotation')]
        if 'keys' in item:
            part.append([[key[field] for field in ('frame', 'position', 'rotation')] for key in item['keys']])
        parts.append(part)
    return {'materials': materials, 'parts': parts, 'frame': wire['frame'],
            'views': [[view[key] for key in ('eye', 'target', 'width')] for view in wire['views']]}
