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
    for f in me.polygons:
        f.use_smooth = smooth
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
    return make(name, b, P(*pos), material, parent, smooth=True)


def empty(name, pos, parent):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.15
    return link(e, parent, P(*pos))


# ------------------------------------------------------------------ palette
TAN = mat("Tan", "#c9b79c", 0.25, 0.7)
HEAD = mat("HeadTan", "#d8c7ab", 0.25, 0.65)
DARK = mat("Dark", "#3a3a3a", 0.3, 0.8)
STEEL = mat("Steel", "#7d858c", 0.7, 0.45)
RUST = mat("Rust", "#9a5a32", 0.2, 0.9)
RUST2 = mat("RustPatch", "#7a3d22", 0.1, 1.0)
FACE = mat("Faceplate", "#1d2228", 0.2, 0.35)
EYE = mat("Eye", "#2b9fd6", 0.0, 0.3, glow=2.0)
BULB = mat("Bulb", "#e0455a", 0.0, 0.3, glow=2.0)
CHEST = mat("Chest", "#7fe08a", 0.0, 0.3, glow=1.5)
TIE = mat("BowTie", "#b0414b", 0.0, 0.8)
GOLD = mat("MarqueeBulb", "#f2d27a", 0.0, 0.4, glow=1.2)
DEAD = mat("DeadBulb", "#6b6250", 0.0, 0.6)

ROOT = {}


# ------------------------------------------------------------------ steps
def step_treads():
    root = ROOT["bozo"]
    box("Chassis", (0.8, 0.2, 1.2), (0, 0.42, 0), DARK, root, bevel=0.03)
    for s in (-1, 1):
        box("Tread", (0.38, 0.42, 1.7), (s * 0.56, 0.25, 0), DARK, root, bevel=0.12)
        for z in (-0.55, 0, 0.55):
            cyl("Wheel", 0.17, 0.06, (s * 0.76, 0.25, z), STEEL, root, axis="x")
            cyl("Hub", 0.06, 0.08, (s * 0.78, 0.25, z), RUST, root, axis="x", segs=8)
        for i in range(7):
            box("Cleat", (0.4, 0.04, 0.08), (s * 0.56, 0.47, -0.72 + i * 0.24), STEEL, root)


def step_torso():
    root = ROOT["bozo"]
    box("Waist", (1.1, 0.08, 0.95), (0, 0.48, 0), DARK, root)
    box("Torso", (1.2, 1.1, 1.0), (0, 1.0, 0), TAN, root, bevel=0.08)
    box("Collar", (1.26, 0.12, 1.06), (0, 1.5, 0), RUST, root, bevel=0.03)
    box("Backpack", (0.7, 0.6, 0.2), (0, 1.05, -0.58), STEEL, root, bevel=0.04)
    for i in range(4):
        box("Fin", (0.6, 0.03, 0.08), (0, 0.85 + i * 0.13, -0.7), DARK, root)


def step_chest():
    root = ROOT["bozo"]
    box("ChestFrame", (0.74, 0.34, 0.04), (0, 1.15, 0.5), FACE, root, bevel=0.015)
    box("Chest", (0.6, 0.22, 0.01), (0, 1.15, 0.525), CHEST, root)
    for i, y in enumerate((0.86, 0.93)):
        box("Speaker", (0.46 - i * 0.1, 0.03, 0.02), (0, y, 0.505), FACE, root)
    # old entertainer: a row of marquee bulbs on the collar, one burnt out
    for i in range(6):
        ball("Marquee", 0.04, (-0.5 + i * 0.2, 1.5, 0.535), DEAD if i == 4 else GOLD, root, segs=8)
    # and a faded bow tie
    for s in (-1, 1):
        cyl("BowTie", 0.1 if s < 0 else 0.015, 0.16, (s * 0.085, 1.62, 0.44), TIE, root, axis="x",
            r2=0.1 if s > 0 else 0.015, segs=10)
    ball("Knot", 0.045, (0, 1.62, 0.46), TIE, root, segs=8)


def step_wear():
    root = ROOT["bozo"]
    box("RustPatch", (0.01, 0.25, 0.3), (0.605, 0.85, 0.15), RUST2, root)
    box("RustPatch", (0.01, 0.18, 0.2), (-0.605, 1.22, -0.22), RUST2, root)
    box("RustPatch", (0.2, 0.14, 0.01), (-0.4, 0.6, 0.505), RUST2, root)
    box("RepairPlate", (0.012, 0.3, 0.34), (-0.61, 0.8, 0.12), STEEL, root, bevel=0.01)
    for dy, dz in ((0.12, 0.14), (-0.12, 0.14), (0.12, -0.14), (-0.12, -0.14)):
        ball("Rivet", 0.025, (-0.62, 0.8 + dy, 0.12 + dz), DARK, root, segs=6)


def step_head():
    root = ROOT["bozo"]
    cyl("Neck", 0.14, 0.3, (0, 1.68, 0), STEEL, root)
    head = ROOT["head"] = empty("Head", (0, 1.95, 0), root)
    box("HeadShell", (1.0, 0.7, 0.8), (0, 0, 0), HEAD, head, bevel=0.1)
    box("Faceplate", (0.82, 0.44, 0.03), (0, 0.02, 0.4), FACE, head, bevel=0.03)
    for s in (-1, 1):
        cyl("EyeRim", 0.15, 0.04, (s * 0.22, 0.06, 0.41), STEEL, head, axis="z")
        ball("Eye_L" if s > 0 else "Eye_R", 0.12, (s * 0.22, 0.06, 0.43), EYE, head, squash=(1, 1, 0.55))
        cyl("Ear", 0.15, 0.12, (s * 0.55, 0, 0), RUST, head, axis="x")
        cyl("EarBolt", 0.05, 0.05, (s * 0.63, 0, 0), STEEL, head, axis="x", segs=8)
    for i in range(5):
        box("SmileLED", (0.06, 0.03, 0.02), (-0.16 + i * 0.08, -0.13 - (0.02 if i in (1, 2, 3) else 0), 0.42), GOLD, head)


def step_antenna():
    head = ROOT["head"]
    cyl("AntennaBase", 0.07, 0.06, (0.15, 0.37, 0), DARK, head)
    cyl("Antenna", 0.025, 0.5, (0.15, 0.62, 0), DARK, head, segs=8)
    ball("Bulb", 0.09, (0.15, 0.88, 0), BULB, head)
    stub = cyl("BrokenAntenna", 0.02, 0.2, (-0.25, 0.44, 0), STEEL, head, segs=6)
    stub.rotation_euler = Euler((0.0, -0.6, 0.0))   # snapped and bent over


def step_arms():
    root = ROOT["bozo"]
    for s, name in ((-1, "Arm_R"), (1, "Arm_L")):
        arm = empty(name, (s * 0.68, 1.4, 0), root)
        ball("Shoulder", 0.14, (0, 0, 0), STEEL, arm)
        cyl("UpperArm", 0.07, 0.4, (0, -0.24, 0), TAN, arm)
        ball("Elbow", 0.09, (0, -0.45, 0), DARK, arm)
        cyl("Forearm", 0.06, 0.3, (0, -0.62, 0), TAN, arm)
        cyl("Wrist", 0.08, 0.05, (0, -0.78, 0), DARK, arm)
        for p in (-1, 1):
            box("Pincer", (0.04, 0.14, 0.08), (p * 0.05, -0.88, 0), STEEL, arm, bevel=0.01)


STEPS = [("treads", step_treads), ("body", step_torso), ("chest, bulbs and bow tie", step_chest),
         ("rust and repairs", step_wear), ("head and eyes", step_head), ("antenna", step_antenna),
         ("arms", step_arms)]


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
