"""Build Bozo's 3D model in Blender and export it as a small .glb for the 3D world.

Watch him being built, piece by piece, in the Blender window:

    /Applications/Blender.app/Contents/MacOS/Blender --factory-startup \
        --python tools/bozo_model.py -- web/models/bozo.glb --watch

Or build it without a window (a few seconds):

    /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
        --python tools/bozo_model.py -- web/models/bozo.glb

The model is made only from code (boxes, cylinders, spheres), no images.
Layout numbers below are in the 3D page's units (three.js: y is up, Bozo faces +z),
and match the old block-built Bozo so lessons, bolts and the battery bar still line up.

Node names the page looks for (anything else is just body):
    Head            pivot of the head (nods, turns)
    Arm_R / Arm_L   shoulder pivots (Arm_R is at x < 0, Arm_L carries the paper)
    Eye_R / Eye_L   eyes (colour follows his mood, they flicker when he glitches)
    Bulb            antenna bulb (gold when proud)
    Chest           battery bar on his chest (shrinks as the battery runs down)
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = next((a for a in argv if not a.startswith("--")), "web/models/bozo.glb")
WATCH = "--watch" in argv and not bpy.app.background
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else ""


# ------------------------------------------------------------------ helpers
def P(x, y, z):
    """three.js position (y up, front +z) -> Blender (z up, front -y)."""
    return Vector((x, -z, y))


def S(x, y, z):
    return Vector((x, z, y))


MATS = {}


def mat(name, color, metal=0.1, rough=0.75, glow=0.0):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    c = tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c) + (1.0,)
    bsdf.inputs["Base Color"].default_value = lin
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    if glow:
        bsdf.inputs["Emission Color"].default_value = lin
        bsdf.inputs["Emission Strength"].default_value = glow
    m.diffuse_color = lin
    MATS[name] = m
    return m


def link(obj, parent, pos):
    bpy.context.scene.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    obj.location = pos
    return obj


def make(name, build, pos, material, parent, smooth=False, bevel=0.0):
    bm = bmesh.new()
    build(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:   # smooth round sides, but keep flat end caps crisp
        f.use_smooth = smooth and (smooth == "all" or len(f.vertices) <= 4)
    me.materials.append(material)
    obj = link(bpy.data.objects.new(name, me), parent, pos)
    if bevel:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        mod.limit_method = "ANGLE"
    return obj


def box(name, size, pos, material, parent, bevel=0.0):
    sx, sy, sz = S(*size)

    def b(bm):
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    return make(name, b, P(*pos), material, parent, bevel=bevel)


AXIS = {"y": Matrix.Identity(4), "x": Matrix.Rotation(math.pi / 2, 4, "Y"),
        "z": Matrix.Rotation(math.pi / 2, 4, "X")}


def cyl(name, r, depth, pos, material, parent, axis="y", r2=None, segs=16):
    def b(bm):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r,
                              radius2=r if r2 is None else r2, depth=depth, matrix=AXIS[axis])
    return make(name, b, P(*pos), material, parent, smooth=True)


def ball(name, r, pos, material, parent, squash=(1, 1, 1), segs=14):
    sx, sy, sz = S(*squash)

    def b(bm):
        bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=max(6, segs // 2), radius=r)
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    return make(name, b, P(*pos), material, parent, smooth="all")


def empty(name, pos, parent):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.15
    return link(e, parent, P(*pos))


def stadium(name, length, height, width, pos, material, parent, segs=10, bevel=0.0):
    """A long rounded slab (side view: a running track), lying along z, extruded along x.
    Used for his tread belts and the fenders over them."""
    r = height / 2
    half = length / 2 - r

    def b(bm):
        pts = []
        for i in range(segs + 1):     # front end, then back end
            a = -math.pi / 2 + math.pi * i / segs
            pts.append((half + r * math.cos(a), r * math.sin(a)))
        for i in range(segs + 1):
            a = math.pi / 2 + math.pi * i / segs
            pts.append((-half + r * math.cos(a), r * math.sin(a)))
        # three.js z (front) -> Blender -y, three.js y -> Blender z
        verts = [bm.verts.new((-width / 2, -z, y)) for z, y in pts]
        face = bm.faces.new(verts)
        ext = bmesh.ops.extrude_face_region(bm, geom=[face])
        moved = [v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=(width, 0, 0), verts=moved)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return make(name, b, P(*pos), material, parent, bevel=bevel)


def rod(name, a, b, r, material, parent, segs=8):
    """A thin round bar from point a to point b (three.js units, in the parent's space)."""
    va, vb = P(*a), P(*b)
    d = vb - va

    def bld(bm):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=d.length)
    o = make(name, bld, (va + vb) / 2, material, parent, smooth=True)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    return o


def tilt(obj, x=0.0, y=0.0, z=0.0):
    """Rotate a part in three.js axes (x = nod forward, y = turn, z = roll)."""
    obj.rotation_euler = Euler((x, -z, y))
    return obj


# ------------------------------------------------------------------ palette
# Bozo's own colours: faded show-cream paint, rust-orange trim, a red bow tie, gold show bulbs
# and blue lens eyes. He is a scrappy salvage rover now, but still the old entertainer.
TAN = mat("Tan", "#c9b79c", 0.25, 0.7)
HEAD = mat("HeadTan", "#d8c7ab", 0.25, 0.65)
DARK = mat("Dark", "#3a3a3a", 0.3, 0.8)
RUBBER = mat("TreadRubber", "#2a2826", 0.0, 0.95)
STEEL = mat("Steel", "#7d858c", 0.7, 0.45)
BRASS = mat("Brass", "#a8874a", 0.8, 0.4)
RUST = mat("Rust", "#9a5a32", 0.2, 0.9)
RUST2 = mat("RustPatch", "#7a3d22", 0.1, 1.0)
STRIPE = mat("ShowStripe", "#9c3a3f", 0.1, 0.8)
FACE = mat("Faceplate", "#1d2228", 0.2, 0.35)
GLASS = mat("LensGlass", "#10161c", 0.0, 0.08)
SOLAR = mat("SolarCell", "#1f2c48", 0.4, 0.25)
TAPE = mat("PatchTape", "#8d8a80", 0.0, 0.9)
EYE = mat("Eye", "#2b9fd6", 0.0, 0.3, glow=2.0)
BULB = mat("Bulb", "#e0455a", 0.0, 0.3, glow=2.0)
CHEST = mat("Chest", "#7fe08a", 0.0, 0.3, glow=1.5)
TIE = mat("BowTie", "#b0414b", 0.0, 0.8)
GOLD = mat("MarqueeBulb", "#f2d27a", 0.0, 0.4, glow=1.2)
LAMP = mat("HeadLamp", "#fff1c8", 0.0, 0.2, glow=1.5)
DEAD = mat("DeadBulb", "#6b6250", 0.0, 0.6)

ROOT = {}


# ------------------------------------------------------------------ steps
# Layout (three.js units, Bozo faces +z). The pivots stay where the page expects them:
# Head at (0, 1.95, 0), Arm_R at (-0.68, 1.4, 0), Arm_L at (0.68, 1.4, 0).
def step_treads():
    root = ROOT["bozo"]
    box("Frame", (0.86, 0.14, 1.36), (0, 0.5, 0), DARK, root, bevel=0.03)
    for s in (-1, 1):
        x = s * 0.6
        stadium("TreadBelt", 1.86, 0.48, 0.34, (x, 0.25, 0), RUBBER, root, bevel=0.03)
        for i in range(13):            # cleats on top and underneath the belt
            z = -0.66 + i * 0.11
            box("Cleat", (0.36, 0.035, 0.05), (x, 0.495, z), RUBBER, root)
            box("Cleat", (0.36, 0.035, 0.05), (x, 0.005, z), RUBBER, root)
        for k in range(10):            # and round the two curved ends
            a = -math.pi / 2 + math.pi * (k + 0.5) / 10
            for end, sgn in ((0.69, 1), (-0.69, -1)):
                c = box("Cleat", (0.36, 0.035, 0.05), (x, 0.25 + 0.245 * math.sin(a), end + sgn * 0.245 * math.cos(a)), RUBBER, root)
                tilt(c, x=sgn * (math.pi / 2 - a))
        ox = s * 0.775
        for z in (-0.42, -0.14, 0.14, 0.42):   # road wheels
            cyl("RoadWheel", 0.15, 0.05, (ox, 0.2, z), STEEL, root, axis="x", segs=18)
            cyl("Hub", 0.055, 0.07, (s * 0.795, 0.2, z), RUST, root, axis="x", segs=8)
        for z, r in ((0.69, 0.2), (-0.69, 0.19)):    # drive sprocket at the front, idler at the back
            cyl("Sprocket", r, 0.06, (ox, 0.25, z), DARK, root, axis="x", segs=20)
            cyl("SprocketRim", r * 0.72, 0.075, (s * 0.785, 0.25, z), STEEL, root, axis="x", segs=20)
            for k in range(5):
                a = k * 2 * math.pi / 5
                cyl("Bolt", 0.022, 0.09, (s * 0.79, 0.25 + 0.09 * math.sin(a), z + 0.09 * math.cos(a)), BRASS, root, axis="x", segs=6)
        # a bent fender over each belt, a little wider than the belt, on two coil springs
        f = stadium("Fender", 1.62, 0.06, 0.42, (x, 0.585, -0.02), RUST, root, bevel=0.01)
        tilt(f, x=0.03 * s)
        box("FenderLip", (0.42, 0.14, 0.04), (x, 0.53, 0.8), RUST, root, bevel=0.01)
        for z in (-0.45, 0.45):
            cyl("Spring", 0.045, 0.1, (s * 0.44, 0.55, z), STEEL, root, segs=8)
    # front bumper with two headlamps (one is cracked and dark)
    box("Bumper", (1.18, 0.08, 0.08), (0, 0.66, 0.74), STEEL, root, bevel=0.02)
    for s in (-1, 1):
        rod("BumperStay", (s * 0.3, 0.6, 0.55), (s * 0.3, 0.66, 0.72), 0.03, DARK, root)
        cyl("LampCan", 0.09, 0.1, (s * 0.42, 0.78, 0.74), DARK, root, axis="z", segs=14)
        cyl("HeadLamp", 0.07, 0.02, (s * 0.42, 0.78, 0.795), LAMP if s > 0 else DEAD, root, axis="z", segs=14)
    tilt(box("LampCrack", (0.1, 0.008, 0.005), (-0.42, 0.79, 0.807), DARK, root), z=0.7)


def step_torso():
    root = ROOT["bozo"]
    # a wide, low hull: an old show cabinet bolted onto a salvage chassis
    box("Torso", (1.2, 0.9, 1.06), (0, 1.03, -0.02), TAN, root, bevel=0.09)
    box("Skirt", (1.24, 0.1, 1.1), (0, 0.62, -0.02), DARK, root, bevel=0.02)
    box("Collar", (1.26, 0.1, 1.12), (0, 1.5, -0.02), RUST, root, bevel=0.03)
    box("Lid", (1.1, 0.05, 0.98), (0, 1.565, -0.04), TAN, root, bevel=0.02)
    for s in (-1, 1):                   # faded show stripes down both sides
        box("ShowStripe", (0.012, 0.08, 0.96), (s * 0.603, 1.18, -0.02), STRIPE, root)
        box("ShowStripe", (0.012, 0.03, 0.96), (s * 0.603, 1.08, -0.02), STRIPE, root)
        for i in range(4):
            box("Vent", (0.012, 0.025, 0.3), (s * 0.603, 0.78 + i * 0.05, -0.3), FACE, root)
    # turret ring the head turns on
    cyl("TurretRing", 0.36, 0.06, (0, 1.6, 0), DARK, root, segs=24)
    cyl("TurretBearing", 0.3, 0.05, (0, 1.65, 0), STEEL, root, segs=24)
    # back: battery pack with cooling fins, a folding solar wing and a tow hook
    box("Backpack", (0.8, 0.62, 0.2), (0, 1.02, -0.62), STEEL, root, bevel=0.04)
    for i in range(5):
        box("Fin", (0.68, 0.03, 0.07), (0, 0.82 + i * 0.1, -0.75), DARK, root)
    wing = empty("SolarWing", (0, 1.58, -0.5), root)
    tilt(wing, x=-0.55)
    box("SolarFrame", (0.86, 0.03, 0.5), (0, 0, -0.25), STEEL, wing, bevel=0.01)
    for i in range(3):
        for j in range(2):
            box("SolarCell", (0.25, 0.012, 0.2), (-0.28 + i * 0.28, 0.02, -0.13 - j * 0.23), SOLAR, wing)
    box("SolarCell", (0.25, 0.014, 0.2), (0.28, 0.021, -0.36), RUST2, wing)   # one cell long dead
    cyl("Hinge", 0.025, 0.86, (0, 0, 0), DARK, wing, axis="x", segs=8)
    tilt(cyl("TowHook", 0.05, 0.02, (0, 0.66, -0.82), STEEL, root, axis="z", segs=10), y=0.3)
    cyl("TailLamp", 0.05, 0.03, (0.42, 0.72, -0.75), BULB, root, axis="z", segs=10)


def step_chest():
    root = ROOT["bozo"]
    # a sloped dashboard on the front with his battery bar
    dash = box("Dash", (0.86, 0.42, 0.06), (0, 1.17, 0.52), FACE, root, bevel=0.02)
    tilt(dash, x=-0.12)
    box("ChestFrame", (0.7, 0.28, 0.02), (0, 1.13, 0.555), STEEL, root, bevel=0.01)
    box("Chest", (0.6, 0.17, 0.01), (0, 1.13, 0.57), CHEST, root)
    for i in range(3):
        box("Speaker", (0.5 - i * 0.08, 0.025, 0.02), (0, 0.9 + i * 0.045, 0.52), FACE, root)
    for i, m in enumerate((GOLD, BULB, DEAD)):
        cyl("Switch", 0.022, 0.03, (-0.3 + i * 0.065, 1.335, 0.56), m, root, axis="z", segs=8)
    cyl("Dial", 0.045, 0.03, (0.3, 1.335, 0.56), BRASS, root, axis="z", segs=16)
    # the old entertainer: marquee bulbs along the front edge (one burnt out) ...
    for i in range(7):
        ball("Marquee", 0.038, (-0.48 + i * 0.16, 1.5, 0.555), DEAD if i == 5 else GOLD, root, segs=8)
    # ... and a faded bow tie under his chin
    for s in (-1, 1):
        cyl("BowTie", 0.1 if s < 0 else 0.015, 0.16, (s * 0.085, 1.64, 0.4), TIE, root, axis="x",
            r2=0.1 if s > 0 else 0.015, segs=10)
    ball("Knot", 0.045, (0, 1.64, 0.42), TIE, root, segs=8)


def step_wear():
    root = ROOT["bozo"]
    box("RustPatch", (0.01, 0.22, 0.3), (0.607, 0.82, 0.2), RUST2, root)
    box("RustPatch", (0.01, 0.16, 0.2), (-0.607, 1.3, -0.3), RUST2, root)
    box("RustPatch", (0.22, 0.12, 0.01), (-0.36, 0.76, 0.515), RUST2, root)
    box("RepairPlate", (0.012, 0.28, 0.32), (-0.612, 0.86, 0.2), STEEL, root, bevel=0.01)
    for dy, dz in ((0.11, 0.13), (-0.11, 0.13), (0.11, -0.13), (-0.11, -0.13)):
        ball("Rivet", 0.024, (-0.622, 0.86 + dy, 0.2 + dz), DARK, root, segs=6)
    # tape over a crack on the lid, and a loose cable looping out of the side
    tilt(box("PatchTape", (0.3, 0.008, 0.07), (0.25, 1.595, 0.2), TAPE, root), y=0.6)
    tilt(box("PatchTape", (0.3, 0.008, 0.07), (0.25, 1.597, 0.2), TAPE, root), y=-0.5)
    pts = [(0.6, 1.36, -0.1), (0.66, 1.28, -0.05), (0.68, 1.18, 0.05), (0.65, 1.12, 0.16), (0.61, 1.15, 0.26)]
    for a, b in zip(pts, pts[1:]):
        rod("LooseCable", a, b, 0.018, STRIPE, root, segs=6)
    # a toolbox strapped to his left side
    box("Toolbox", (0.12, 0.2, 0.34), (0.66, 0.85, -0.25), STRIPE, root, bevel=0.02)
    box("Strap", (0.14, 0.22, 0.03), (0.66, 0.85, -0.25), DARK, root)


def step_head():
    root = ROOT["bozo"]
    head = ROOT["head"] = empty("Head", (0, 1.95, 0), root)
    # a yoke on the turret holds the head on side hubs, like an old film camera on its mount
    cyl("YokeBase", 0.26, 0.06, (0, -0.27, 0), STEEL, head, segs=20)
    for s in (-1, 1):
        box("Yoke", (0.06, 0.32, 0.16), (s * 0.5, -0.12, 0), STEEL, head, bevel=0.02)
        rod("YokeArm", (s * 0.2, -0.26, 0), (s * 0.47, -0.24, 0), 0.04, STEEL, head)
        cyl("Ear", 0.12, 0.08, (s * 0.53, 0, 0), RUST, head, axis="x", segs=16)
        cyl("EarBolt", 0.045, 0.1, (s * 0.56, 0, 0), BRASS, head, axis="x", segs=8)
    # wide projector-box head, with a brow hood and two lens eyes of different sizes
    box("HeadShell", (0.86, 0.46, 0.62), (0, 0.02, -0.02), HEAD, head, bevel=0.11)
    box("Faceplate", (0.74, 0.32, 0.03), (0, 0.0, 0.29), FACE, head, bevel=0.03)
    brow = box("Brow", (0.82, 0.04, 0.16), (0, 0.24, 0.27), RUST, head, bevel=0.015)
    tilt(brow, x=0.18)
    for s, r, name in ((1, 0.14, "Eye_L"), (-1, 0.105, "Eye_R")):
        x = s * 0.19
        cyl("LensBarrel", r + 0.03, 0.12, (x, 0.02, 0.33), STEEL, head, axis="z", segs=20)
        cyl("FocusRing", r + 0.04, 0.03, (x, 0.02, 0.36), DARK, head, axis="z", segs=20)
        cyl("LensGlass", r, 0.02, (x, 0.02, 0.39), GLASS, head, axis="z", segs=20)
        ball(name, r * 0.48, (x, 0.02, 0.395), EYE, head, squash=(1, 1, 0.45))
        lid = box("EyeLid", (2 * r + 0.06, 0.025, 0.1), (x, 0.02 + r + 0.03, 0.37), STEEL, head, bevel=0.008)
        tilt(lid, x=0.2, z=-0.12 * s)
    # little speaker grille for a mouth, with his smile lights
    for i in range(5):
        box("SmileLED", (0.05, 0.025, 0.02), (-0.12 + i * 0.06, -0.12 - (0.018 if i in (1, 2, 3) else 0), 0.305), GOLD, head)
    # an old film reel on the back of his head: he used to run the picture shows
    cyl("Reel", 0.16, 0.035, (-0.16, 0.36, -0.12), STEEL, head, axis="x", segs=24)
    cyl("ReelHub", 0.04, 0.06, (-0.16, 0.36, -0.12), DARK, head, axis="x", segs=8)
    for k in range(5):
        a = k * 2 * math.pi / 5
        cyl("ReelHole", 0.035, 0.045, (-0.16, 0.36 + 0.09 * math.sin(a), -0.12 + 0.09 * math.cos(a)), FACE, head, axis="x", segs=8)
    box("ReelPost", (0.05, 0.12, 0.05), (-0.16, 0.24, -0.12), DARK, head)


def step_antenna():
    head = ROOT["head"]
    cyl("AntennaBase", 0.06, 0.06, (0.22, 0.25, -0.1), DARK, head)
    cyl("Antenna", 0.022, 0.5, (0.22, 0.5, -0.1), DARK, head, segs=8)
    for k in range(3):
        cyl("AntennaCoil", 0.035, 0.02, (0.22, 0.36 + k * 0.08, -0.1), BRASS, head, segs=8)
    ball("Bulb", 0.08, (0.22, 0.79, -0.1), BULB, head)
    stub = cyl("BrokenAntenna", 0.018, 0.2, (0.36, 0.32, 0.08), STEEL, head, segs=6)
    stub.rotation_euler = Euler((0.0, 0.7, 0.0))   # snapped and bent over


def step_arms():
    root = ROOT["bozo"]
    for s, name in ((-1, "Arm_R"), (1, "Arm_L")):
        arm = empty(name, (s * 0.68, 1.4, 0), root)
        cyl("ShoulderMount", 0.13, 0.08, (-s * 0.03, 0, 0), DARK, arm, axis="x", segs=16)
        ball("Shoulder", 0.1, (s * 0.02, 0, 0), STEEL, arm)
        # upper arm: a rail with a piston riding beside it
        box("UpperArm", (0.08, 0.4, 0.1), (s * 0.02, -0.24, 0), TAN, arm, bevel=0.02)
        cyl("Piston", 0.025, 0.3, (s * 0.02, -0.22, 0.08), STEEL, arm, segs=8)
        cyl("Elbow", 0.07, 0.12, (s * 0.02, -0.45, 0), DARK, arm, axis="x", segs=12)
        cyl("Forearm", 0.045, 0.28, (s * 0.02, -0.61, 0), STEEL, arm, segs=10)
        cyl("Wrist", 0.07, 0.05, (s * 0.02, -0.76, 0), RUST, arm, segs=12)
        box("Palm", (0.12, 0.06, 0.12), (s * 0.02, -0.81, 0), DARK, arm, bevel=0.015)
        # a three-finger grabber: two in front, a thumb behind
        for fx, fz, side in ((-0.04, 0.04, 1), (0.04, 0.04, 1), (0, -0.045, -1)):
            f = box("Finger", (0.035, 0.11, 0.03), (s * 0.02 + fx, -0.88, fz), STEEL, arm, bevel=0.008)
            tilt(f, x=-0.25 * side)
            t = box("FingerTip", (0.035, 0.06, 0.03), (s * 0.02 + fx, -0.955, fz + side * 0.0), RUBBER, arm, bevel=0.008)
            tilt(t, x=0.35 * side)


STEPS = [("treads", step_treads), ("body", step_torso), ("dashboard, bulbs and bow tie", step_chest),
         ("rust and repairs", step_wear), ("head and lens eyes", step_head), ("antenna", step_antenna),
         ("grabber arms", step_arms)]


# ------------------------------------------------------------------ scene
def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def export():
    out = os.path.abspath(OUT)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_yup=True,
                              export_cameras=False, export_lights=False, export_extras=False)
    tris = sum(len(o.data.loop_triangles) or len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print("Bozo exported: %s (%d KB, %d objects)" % (out, os.path.getsize(out) // 1024, len(bpy.data.objects)))
    return out, tris


def render_preview(path):
    scene = bpy.context.scene
    cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
    scene.collection.objects.link(cam)
    cam.location = (3.6, -5.2, 3.0)
    cam.rotation_euler = (Vector((0, 0, 1.25)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.light = "STUDIO"
    scene.render.resolution_x = scene.render.resolution_y = 800
    scene.render.filepath = os.path.abspath(path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)


def view3d():
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                return win, area
    return None, None


def frame_view():
    win, area = view3d()
    if not area:
        return
    sp = area.spaces.active
    sp.shading.type = "MATERIAL"
    sp.overlay.show_relationship_lines = False
    r3d = sp.region_3d
    r3d.view_perspective = "PERSP"
    r3d.view_rotation = Euler((math.radians(72), 0, math.radians(32))).to_quaternion()
    r3d.view_location = (0, 0, 1.25)
    r3d.view_distance = 6.5


def status(text):
    try:
        bpy.context.workspace.status_text_set(text)
    except Exception:
        pass
    print(text)


def build_all():
    clear()
    ROOT["bozo"] = empty("Bozo", (0, 0, 0), None)
    for _, fn in STEPS:
        fn()


def watch():
    clear()
    ROOT["bozo"] = empty("Bozo", (0, 0, 0), None)
    frame_view()
    todo = list(STEPS)

    def tick():
        if not todo:
            export()
            status("Bozo is built and exported to %s. Drag with the middle mouse button to look around." % OUT)
            return None
        label, fn = todo.pop(0)
        status("Building Bozo: %s ..." % label)
        fn()
        return 2.5
    bpy.app.timers.register(tick, first_interval=2.0)


if WATCH:
    watch()
else:
    build_all()
    export()
    if PREVIEW:
        render_preview(PREVIEW)
