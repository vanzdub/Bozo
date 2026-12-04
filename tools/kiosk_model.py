"""Build Tim Bolts, the old coffee kiosk, in Blender and export it as a small .glb.

Tim Bolts is an original parody kiosk: its own teal-and-cream look and a lightning-bolt
emblem, not any real chain's branding. Watch it being built, piece by piece:

    /Applications/Blender.app/Contents/MacOS/Blender --factory-startup \
        --python tools/kiosk_model.py -- web/models/kiosk.glb --watch

Or build it without a window (a few seconds), optionally with a preview render:

    /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
        --python tools/kiosk_model.py -- web/models/kiosk.glb --preview /tmp/kiosk.png

Made only from code (boxes, cylinders, a few extruded shapes), no images. Layout numbers
are in the kiosk's own three.js units (y up, the serving window faces +z) and match the
old block-built kiosk in web/world.js, so the sign, menu board, open light, serving arm
and Bozo's steaming cup (all still drawn by the page) line up with it.

Before export every piece is merged into one mesh per material, so the page draws the
whole kiosk in about a dozen draw calls. One node keeps its name for the page:
    Window      the back of the serving hatch (the page makes it glow while open)
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = next((a for a in argv if not a.startswith("--") and not a.endswith(".png")), "web/models/kiosk.glb")
WATCH = "--watch" in argv and not bpy.app.background
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else ""
KEEP = {"Window"}     # node names the page looks for: never merged away


# ------------------------------------------------------------------ helpers (as in bozo_model.py)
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


def make(name, build, pos, material, parent, smooth=False, bevel=0.0, rot=None):
    bm = bmesh.new()
    build(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = smooth
    me.materials.append(material)
    obj = link(bpy.data.objects.new(name, me), parent, pos)
    if rot:
        obj.rotation_euler = Euler(rot)   # three.js rotation.x / rotation.y map to Blender x / z
    if bevel:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 1
        mod.limit_method = "ANGLE"
    return obj


def box(name, size, pos, material, parent, bevel=0.0, rot=None):
    sx, sy, sz = S(*size)

    def b(bm):
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    return make(name, b, P(*pos), material, parent, bevel=bevel, rot=rot)


AXIS = {"y": Matrix.Identity(4), "x": Matrix.Rotation(math.pi / 2, 4, "Y"),
        "z": Matrix.Rotation(math.pi / 2, 4, "X")}


def cyl(name, r, depth, pos, material, parent, axis="y", r2=None, segs=16, rot=None):
    def b(bm):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r,
                              radius2=r if r2 is None else r2, depth=depth, matrix=AXIS[axis])
    return make(name, b, P(*pos), material, parent, smooth=True, rot=rot)


def ball(name, r, pos, material, parent, squash=(1, 1, 1), segs=12):
    sx, sy, sz = S(*squash)

    def b(bm):
        bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=max(6, segs // 2), radius=r)
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    return make(name, b, P(*pos), material, parent, smooth=True)


def ring(name, r, thick, pos, material, parent, axis="z", segs=16, minor=6):
    m = {"y": Matrix.Identity(3), "x": Matrix.Rotation(math.pi / 2, 3, "Y"),
         "z": Matrix.Rotation(math.pi / 2, 3, "X")}[axis]

    def b(bm):
        rows = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            row = []
            for j in range(minor):
                t = 2 * math.pi * j / minor
                v = Vector(((r + thick * math.cos(t)) * math.cos(a), (r + thick * math.cos(t)) * math.sin(a),
                            thick * math.sin(t)))
                row.append(bm.verts.new(m @ v))
            rows.append(row)
        for i in range(segs):
            for j in range(minor):
                a, b2 = rows[i], rows[(i + 1) % segs]
                bm.faces.new((a[j], b2[j], b2[(j + 1) % minor], a[(j + 1) % minor]))
    return make(name, b, P(*pos), material, parent, smooth=True)


def prism(name, pts, depth, pos, material, parent, rot=None):
    """A flat shape (x, y points in three.js units, facing +z), extruded `depth` along z."""
    def b(bm):
        front = [bm.verts.new(P(x, y, depth / 2)) for x, y in pts]
        back = [bm.verts.new(P(x, y, -depth / 2)) for x, y in pts]
        f = bm.faces.new(front)
        bm.faces.new(list(reversed(back)))
        n = len(pts)
        for i in range(n):
            bm.faces.new((front[i], back[i], back[(i + 1) % n], front[(i + 1) % n]))
        bm.normal_update()
        if f.normal.dot(Vector((0, -1, 0))) < 0:     # keep the front face pointing at the viewer
            bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    return make(name, b, P(*pos), material, parent, rot=rot)


def empty(name, pos, parent):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.3
    return link(e, parent, P(*pos))


# the lightning bolt from the sign (web/world.js), centred and 1 unit tall
_B = [(60, 18), (30, 70), (54, 70), (40, 112), (88, 52), (62, 52), (80, 18)]
BOLT = [((x - 59) / 94, (65 - y) / 94) for x, y in _B]


def bolt(name, height, depth, pos, material, parent, rot=None):
    return prism(name, [(x * height, y * height) for x, y in BOLT], depth, pos, material, parent, rot=rot)


# ------------------------------------------------------------------ palette (the page's colours)
CREAM = mat("Cream", "#efe3c8", 0.05, 0.6)
TEAL = mat("Teal", "#1f7a78", 0.15, 0.45)
TEAL_DARK = mat("TealDark", "#165755", 0.2, 0.5)
TRIM = mat("Trim", "#2b2f33", 0.3, 0.6)
CHROME = mat("Chrome", "#b9c0c6", 0.9, 0.25)
YELLOW = mat("BoltYellow", "#f2c94c", 0.0, 0.4, glow=0.4)
RUST = mat("Rust", "#8f4a26", 0.1, 0.95)
GLASS = mat("Porthole", "#2a3f4a", 0.6, 0.15)
BULB = mat("SignBulb", "#ffe3a0", 0.0, 0.3, glow=2.5)
SAND = mat("Sand", "#b4592f", 0.0, 0.9)     # the page's ground colour
DEAD = mat("DeadBulb", "#6b6250", 0.0, 0.6)
WINDOW = mat("Window", "#3a2a1c", 0.0, 0.8, glow=0.2)
WOOD = mat("Counter", "#6b4a32", 0.0, 0.55)

ROOT = {}


# ------------------------------------------------------------------ steps
def step_base():
    k = ROOT["kiosk"]
    box("Footing", (5.3, 0.12, 4.3), (0, 0.06, 0), TRIM, k, bevel=0.03)
    box("Skirt", (5.08, 0.5, 4.08), (0, 0.31, 0), TEAL, k, bevel=0.05)
    box("SkirtLip", (5.14, 0.06, 4.14), (0, 0.58, 0), TEAL_DARK, k, bevel=0.02)


def step_booth():
    k = ROOT["kiosk"]
    # back and sides as one shell; the front frames a recessed serving hatch (x -1.5..1.5, y 1.25..2.45)
    box("Shell", (5.0, 2.6, 3.4), (0, 1.9, -0.3), CREAM, k, bevel=0.04)
    box("FrontLow", (5.0, 0.65, 0.6), (0, 0.925, 1.7), CREAM, k, bevel=0.03)
    box("FrontHigh", (5.0, 0.75, 0.6), (0, 2.825, 1.7), CREAM, k, bevel=0.03)
    for s in (-1, 1):
        box("FrontSide", (1.0, 1.2, 0.6), (s * 2.0, 1.85, 1.7), CREAM, k, bevel=0.03)
    for sx in (-1, 1):
        for sz in (-1, 1):
            box("Pillar", (0.28, 2.7, 0.28), (sx * 2.46, 1.95, sz * 1.96), TEAL, k, bevel=0.05)
    # a teal stripe round the middle, broken by the hatch
    box("StripeBack", (5.04, 0.14, 0.05), (0, 2.25, -2.0), TEAL, k)
    for s in (-1, 1):
        box("StripeSide", (0.05, 0.14, 4.0), (s * 2.5, 2.25, 0), TEAL, k)


def step_hatch():
    k = ROOT["kiosk"]
    box("Window", (3.0, 1.2, 0.04), (0, 1.85, 1.42), WINDOW, k)
    box("HatchFloor", (3.0, 0.04, 0.58), (0, 1.27, 1.71), TRIM, k)
    for s in (-1, 1):
        box("HatchFrame", (0.08, 1.32, 0.1), (s * 1.54, 1.85, 2.0), TEAL_DARK, k, bevel=0.02)
    box("HatchFrameTop", (3.16, 0.08, 0.1), (0, 2.49, 2.0), TEAL_DARK, k, bevel=0.02)
    # inside: a shelf, the warm-oil machine and a stack of cups
    box("Shelf", (2.8, 0.05, 0.2), (0, 2.1, 1.54), TRIM, k)
    box("Machine", (0.62, 0.55, 0.3), (0.75, 1.565, 1.6), CHROME, k, bevel=0.04)
    box("MachineFace", (0.5, 0.25, 0.02), (0.75, 1.66, 1.76), TRIM, k)
    for i, x in enumerate((0.62, 0.88)):
        cyl("Spout", 0.025, 0.1, (x, 1.38, 1.79), CHROME, k, segs=8)
        ball("MachineLight", 0.025, (0.6 + i * 0.3, 1.74, 1.775), YELLOW, k, segs=6)
    for i in range(4):
        cyl("CupStack", 0.08 - i * 0.002, 0.11, (1.3, 2.18 + i * 0.07, 1.56), CREAM, k, r2=0.065, segs=10)
    for i in range(3):
        cyl("Jar", 0.07, 0.16, (-0.2 + i * 0.22, 2.2, 1.56), GLASS, k, segs=10)
        cyl("JarLid", 0.072, 0.03, (-0.2 + i * 0.22, 2.295, 1.56), TEAL, k, segs=10)


def step_counter():
    k = ROOT["kiosk"]
    box("CounterTop", (3.5, 0.08, 0.72), (0, 1.22, 2.3), WOOD, k, bevel=0.025)
    box("CounterEdge", (3.54, 0.05, 0.05), (0, 1.17, 2.66), CHROME, k)
    for s in (-1, 1):
        box("Bracket", (0.08, 0.4, 0.08), (s * 1.3, 1.0, 2.16), TRIM, k, rot=(-0.6, 0, 0))
    box("NapkinBox", (0.22, 0.12, 0.14), (-1.3, 1.32, 2.35), TRIM, k, bevel=0.015)


def step_awning():
    k = ROOT["kiosk"]
    tilt = 0.38
    edge_y, edge_z = 2.85 - 0.55 * math.sin(tilt), 2.45 + 0.55 * math.cos(tilt)
    for i in range(6):
        m = CREAM if i % 2 else TEAL
        x = -2.25 + i * 0.9
        box("Awning", (0.9, 0.05, 1.12), (x, 2.85, 2.45), m, k, rot=(tilt, 0, 0))
        # a scalloped valance along the front edge
        pts = [(0.45 * math.cos(math.pi + a * math.pi / 8), -0.2 * math.sin(a * math.pi / 8)) for a in range(9)]
        prism("Valance", [(-0.45, 0.04), *pts[1:-1], (0.45, 0.04)], 0.03, (x, edge_y, edge_z + 0.01), m, k)
    for s in (-1, 1):
        prism("AwningEnd", [(0, 0), (0, 0.41), (0.98, 0)], 0.05,
              (s * 2.72, edge_y - 0.01, 1.98), TEAL_DARK, k, rot=(0, 0, -math.pi / 2))
    box("AwningRail", (5.42, 0.06, 0.06), (0, edge_y + 0.02, edge_z - 0.02), CHROME, k)


def step_roof():
    k = ROOT["kiosk"]
    box("RoofTrim", (5.3, 0.1, 4.3), (0, 3.22, 0), CREAM, k, bevel=0.02)
    box("Roof", (5.6, 0.26, 4.6), (0, 3.4, 0), TEAL, k, bevel=0.08)
    box("RoofCap", (5.2, 0.06, 4.2), (0, 3.55, 0), TEAL_DARK, k, bevel=0.03)
    # a vent and a little solar panel at the back
    cyl("Vent", 0.14, 0.4, (-1.9, 3.78, -1.3), CHROME, k, segs=10)
    cyl("VentCap", 0.22, 0.08, (-1.9, 4.0, -1.3), TRIM, k, r2=0.05, segs=10)
    box("Solar", (1.3, 0.05, 0.8), (0.6, 3.85, -1.4), GLASS, k, rot=(-0.4, 0, 0))
    for s in (-1, 1):
        box("SolarLeg", (0.05, 0.35, 0.05), (0.6 + s * 0.55, 3.72, -1.4), TRIM, k)


def step_sign():
    k = ROOT["kiosk"]
    # the page paints "TIM BOLTS" onto planes at z 1.175 / 1.225; this is the frame and bulbs round them
    box("SignFrame", (3.84, 1.1, 0.03), (-0.5, 4.0, 1.2), TEAL_DARK, k, bevel=0.01)
    for s in (-1, 1):
        box("SignPost", (0.08, 0.3, 0.08), (-0.5 + s * 1.5, 3.55, 1.2), TRIM, k)
    for i in range(10):     # marquee bulbs along the top, one burnt out
        ball("SignBulb", 0.045, (-2.3 + i * 0.4, 4.6, 1.2), DEAD if i == 6 else BULB, k, segs=8)
    # the menu board's frame (the page paints the menu at z 2.03) and the open-light bezel
    box("MenuFrame", (1.22, 0.94, 0.03), (2.0, 1.9, 2.005), TRIM, k, bevel=0.01)
    cyl("LightBezel", 0.17, 0.04, (-2.0, 2.6, 2.01), TRIM, k, axis="z", segs=12)


def step_cup():
    k = ROOT["kiosk"]
    # the big rooftop cup: tapered, a sleeve, a domed lid and a bolt on the front
    cyl("BigCup", 0.55, 0.95, (1.75, 3.98, 1.2), CREAM, k, r2=0.4, segs=20)
    cyl("Sleeve", 0.505, 0.36, (1.75, 3.92, 1.2), TEAL, k, r2=0.455, segs=20)
    cyl("LidRim", 0.58, 0.08, (1.75, 4.48, 1.2), TEAL_DARK, k, segs=20)
    ball("Lid", 0.5, (1.75, 4.5, 1.2), TEAL, k, squash=(1, 0.28, 1), segs=16)
    cyl("Sip", 0.06, 0.08, (1.75, 4.66, 1.45), TRIM, k, segs=8)
    ring("Handle", 0.24, 0.06, (2.28, 3.98, 1.2), CREAM, k, axis="z")
    bolt("CupBolt", 0.42, 0.04, (1.75, 3.92, 1.68), YELLOW, k, rot=(0.08, 0, 0))


def step_emblem():
    k = ROOT["kiosk"]
    # a big bolt on each side wall, in a teal roundel
    for s in (-1, 1):
        cyl("Roundel", 0.62, 0.04, (s * 2.53, 1.75, 0), TEAL, k, axis="x", segs=24)
        ring("RoundelRim", 0.62, 0.035, (s * 2.55, 1.75, 0), CREAM, k, axis="x", segs=24)
        bolt("SideBolt", 0.9, 0.04, (s * 2.57, 1.75, 0), YELLOW, k, rot=(0, 0, s * math.pi / 2))
    # the back door: teal, with a porthole and a handle
    box("Door", (0.95, 2.0, 0.05), (1.2, 1.6, -2.03), TEAL, k, bevel=0.02)
    cyl("Porthole", 0.18, 0.03, (1.2, 2.15, -2.06), GLASS, k, axis="z", segs=16)
    ring("PortRim", 0.18, 0.03, (1.2, 2.15, -2.07), CHROME, k, axis="z")
    box("DoorHandle", (0.06, 0.22, 0.05), (0.85, 1.5, -2.08), CHROME, k)
    box("Step", (1.2, 0.12, 0.4), (1.2, 0.66, -2.2), TRIM, k, bevel=0.02)


def step_wear():
    k = ROOT["kiosk"]
    # it has stood on Mars a long time: rust runs, a patch, sand drifted against the skirt
    for x, y, h in ((-1.7, 2.75, 0.6), (-0.6, 2.85, 0.4), (1.9, 2.75, 0.35), (2.3, 2.8, 0.4)):
        box("RustRun", (0.07, h, 0.01), (x, y - h / 2, 2.005), RUST, k)
    for z, h in ((-1.2, 0.6), (0.9, 0.8)):
        box("RustRun", (0.01, h, 0.08), (-2.505, 2.9 - h / 2, z), RUST, k)
    box("Patch", (0.5, 0.36, 0.02), (-1.3, 0.85, 2.01), RUST, k, bevel=0.01)
    for dx, dy in ((-0.2, 0.13), (0.2, 0.13), (-0.2, -0.13), (0.2, -0.13)):
        ball("Rivet", 0.025, (-1.3 + dx, 0.85 + dy, 2.025), CHROME, k, segs=6)
    for x, z, s in ((-2.3, 2.1, 1.0), (2.2, -2.0, 0.8), (-2.6, -1.0, 0.7)):
        ball("Drift", 0.5 * s, (x, 0.0, z), SAND, k, squash=(1.6, 0.35, 1.0), segs=10)
    # a little bin by the menu board
    cyl("Bin", 0.24, 0.6, (2.9, 0.3, 1.5), TEAL, k, r2=0.21, segs=14)
    cyl("BinBand", 0.245, 0.08, (2.9, 0.42, 1.5), CREAM, k, segs=14)
    cyl("BinLid", 0.26, 0.06, (2.9, 0.63, 1.5), TRIM, k, segs=14)


STEPS = [("base", step_base), ("booth", step_booth), ("serving hatch and oil machine", step_hatch),
         ("counter", step_counter), ("striped awning", step_awning), ("roof", step_roof),
         ("sign frame and bulbs", step_sign), ("the big cup", step_cup),
         ("bolt emblems and back door", step_emblem), ("rust and sand", step_wear)]


# ------------------------------------------------------------------ scene
def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def merge_by_material():
    """One mesh per material (modifiers applied), so the page has few draw calls."""
    dg = bpy.context.evaluated_depsgraph_get()
    root = ROOT["kiosk"]
    inv = root.matrix_world.inverted()
    groups = {}
    for o in list(bpy.data.objects):
        if o.type != "MESH" or o.name in KEEP:
            continue
        groups.setdefault(o.data.materials[0].name, []).append(o)
    for name, objs in groups.items():
        bm = bmesh.new()
        for o in objs:
            me = o.evaluated_get(dg).to_mesh()
            me.transform(inv @ o.matrix_world)
            bm.from_mesh(me)
            o.evaluated_get(dg).to_mesh_clear()
        me = bpy.data.meshes.new("Kiosk" + name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(MATS[name])
        for o in objs:
            bpy.data.objects.remove(o, do_unlink=True)
        link(bpy.data.objects.new("Kiosk" + name, me), root, Vector((0, 0, 0)))


def export():
    merge_by_material()
    out = os.path.abspath(OUT)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_yup=True,
                              export_cameras=False, export_lights=False, export_extras=False,
                              export_texcoords=False)   # no textures, so no UVs: a smaller file
    tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print("Tim Bolts exported: %s (%d KB, %d meshes, %d faces)" % (
        out, os.path.getsize(out) // 1024, sum(o.type == "MESH" for o in bpy.data.objects), tris))
    return out


def render_preview(path):
    scene = bpy.context.scene
    cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
    scene.collection.objects.link(cam)
    cam.location = (8.5, -11.0, 5.2)
    cam.rotation_euler = (Vector((0, 0, 2.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.show_shadows = True
    scene.render.resolution_x, scene.render.resolution_y = 1000, 800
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
    r3d.view_rotation = Euler((math.radians(70), 0, math.radians(35))).to_quaternion()
    r3d.view_location = (0, 0, 2.0)
    r3d.view_distance = 14.0


def status(text):
    try:
        bpy.context.workspace.status_text_set(text)
    except Exception:
        pass
    print(text)


def start():
    clear()
    ROOT["kiosk"] = empty("TimBolts", (0, 0, 0), None)


def build_all():
    start()
    for _, fn in STEPS:
        fn()


def watch():
    start()
    frame_view()
    todo = list(STEPS)

    def tick():
        if not todo:
            export()
            status("Tim Bolts is built and exported to %s. Drag with the middle mouse button to look around." % OUT)
            return None
        label, fn = todo.pop(0)
        status("Building Tim Bolts: %s ..." % label)
        fn()
        return 2.0
    bpy.app.timers.register(tick, first_interval=2.0)


if WATCH:
    watch()
else:
    build_all()
    export()
    if PREVIEW:
        render_preview(PREVIEW)
