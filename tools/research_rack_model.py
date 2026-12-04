"""Build Bozo's research rack in Blender and export it as a small .glb.

His own home-made rack by the back wall of the warehouse, where he pins drawings of pages he
read on his own computer (robot/sketches.py). Scrap pipes, teal planks on welded brackets,
cork panels to pin pictures on, a crossbar with a hanging sign board, a clip lamp and a jar
of pencils. Watch it being built:

    /Applications/Blender.app/Contents/MacOS/Blender --factory-startup \
        --python tools/research_rack_model.py -- web/models/research_rack.glb --watch

Or without a window, optionally with a preview render:

    /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
        --python tools/research_rack_model.py -- web/models/research_rack.glb --preview /tmp/rack.png

Made only from code, no images. Units are the rack's own three.js units (y up, front +z,
centred on the floor), matching web/world.js: 5 m wide, shelves at y 0.55, 1.85 and 3.15,
pictures stand 0.12 m behind the centre line. The page still draws the sign's words and the
pictures. Every piece is merged into one mesh per material before export.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.environ.get("RACK_OUT") or next((a for a in argv if not a.startswith("--") and not a.endswith(".png")),
                                          "web/models/research_rack.glb")
WATCH = "--watch" in argv and not bpy.app.background
PREVIEW = os.environ.get("RACK_PREVIEW") or (argv[argv.index("--preview") + 1] if "--preview" in argv else "")
KEEP = set()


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


# ------------------------------------------------------------------ palette (the page's colours)
TEAL = mat("Teal", "#3f8f86", 0.1, 0.6)
TEAL_DARK = mat("TealDark", "#2f6f68", 0.15, 0.6)
PIPE = mat("Pipe", "#8b8f94", 0.7, 0.4)
RUST = mat("Rust", "#8f4a26", 0.1, 0.95)
CORK = mat("Cork", "#b98a5a", 0.0, 0.95)
FRAME = mat("Frame", "#5b4636", 0.0, 0.8)
BOARD = mat("SignBoard", "#e9dcc0", 0.0, 0.8)
PIN = mat("Pins", "#e0455a", 0.1, 0.4)
LAMP = mat("Lamp", "#c05a32", 0.3, 0.5)
BULB = mat("Bulb", "#ffe3a0", 0.0, 0.3, glow=2.0)
PENCIL = mat("Pencils", "#f2c94c", 0.0, 0.5)
JAR = mat("Jar", "#6b7a80", 0.4, 0.3)
PAPER = mat("Paper", "#f4ead6", 0.0, 0.9)

ROOT = {}
W, SHELVES, TOP = 5.0, (0.55, 1.85, 3.15), 4.3
POSTS = (-2.5, 0.0, 2.5)


# ------------------------------------------------------------------ steps
def step_posts():
    r = ROOT["rack"]
    for i, x in enumerate(POSTS):
        cyl("Post%d" % i, 0.06, TOP, (x, TOP / 2, 0), PIPE, r)
        cyl("Foot%d" % i, 0.14, 0.05, (x, 0.025, 0), PIPE, r)
        cyl("Cap%d" % i, 0.08, 0.06, (x, TOP + 0.03, 0), RUST, r)
        cyl("BackPost%d" % i, 0.045, TOP - 0.1, (x, (TOP - 0.1) / 2, -0.26), PIPE, r)
        for y in SHELVES:   # little welded joints
            cyl("Joint%d_%.1f" % (i, y), 0.08, 0.1, (x, y - 0.06, 0), RUST, r)


def step_cork():
    r = ROOT["rack"]
    bay = W / 2
    for b, cx in enumerate((-W / 4, W / 4)):
        for lvl, y in enumerate(SHELVES):
            h = 1.2
            box("Cork%d%d" % (b, lvl), (bay - 0.16, h, 0.04), (cx, y + 0.06 + h / 2, -0.24), CORK, r)
            box("FrameT%d%d" % (b, lvl), (bay - 0.1, 0.05, 0.06), (cx, y + 0.06 + h, -0.23), FRAME, r)


def step_shelves():
    r = ROOT["rack"]
    for lvl, y in enumerate(SHELVES):
        tilt = (lvl - 1) * 0.008
        box("Shelf%d" % lvl, (W + 0.3, 0.07, 0.55), (0, y, 0.02), TEAL, r, bevel=0.01, rot=(0, tilt, 0))
        box("Lip%d" % lvl, (W + 0.3, 0.12, 0.04), (0, y + 0.03, 0.3), TEAL_DARK, r, rot=(0, tilt, 0))
        for x in POSTS:   # triangle brackets under each shelf
            prism("Bracket%d_%.1f" % (lvl, x), [(0, 0), (0.3, 0), (0, -0.3)], 0.03,
                  (x + 0.04, y - 0.04, 0.0), PIPE, r, rot=(0, 0, -math.pi / 2))


def step_crossbar_and_sign():
    r = ROOT["rack"]
    cyl("Crossbar", 0.05, W, (0, TOP - 0.05, 0), PIPE, r, axis="x")
    for x in (-0.9, 0.9):   # two hooks and wires holding the sign board up above the bar
        cyl("Wire%.1f" % x, 0.012, 0.3, (x, TOP + 0.1, 0.02), PIPE, r)
    box("SignBoard", (2.6, 0.55, 0.05), (0, TOP + 0.5, 0.04), BOARD, r, rot=(0, 0.03, 0))
    box("SignEdge", (2.7, 0.62, 0.03), (0, TOP + 0.5, 0.005), FRAME, r, rot=(0, 0.03, 0))


def step_props():
    r = ROOT["rack"]
    # a clip lamp on the crossbar, leaning over the top shelf
    cyl("LampArm", 0.02, 0.6, (1.6, TOP + 0.05, 0.15), PIPE, r, rot=(0.9, 0, 0))
    cyl("LampShade", 0.16, 0.22, (1.6, TOP - 0.05, 0.42), LAMP, r, r2=0.06, rot=(0.6, 0, 0))
    ball("LampBulb", 0.07, (1.6, TOP - 0.14, 0.48), BULB, r)
    # a jar of pencils at the end of the middle shelf
    cyl("Jar", 0.1, 0.24, (2.25, SHELVES[1] + 0.16, 0.1), JAR, r)
    for i, (dx, dz, lean) in enumerate([(-0.03, 0, 0.1), (0.03, 0.02, -0.15), (0, -0.03, 0.05)]):
        cyl("Pencil%d" % i, 0.012, 0.36, (2.25 + dx, SHELVES[1] + 0.33, 0.1 + dz), PENCIL, r, rot=(lean, 0, lean))
    # push-pins waiting in the cork, and a crumpled try on the floor
    for i, (x, y) in enumerate([(-2.25, 1.6), (2.3, 2.9), (-0.15, 4.0), (0.2, 1.62)]):
        ball("Pin%d" % i, 0.025, (x, y, -0.2), PIN, r)
    ball("Crumple", 0.11, (1.3, 0.11, 0.55), PAPER, r, squash=(1.1, 0.85, 1.0), segs=7)
    box("RolledSheets", (0.5, 0.08, 0.08), (-1.9, 0.63, 0.15), PAPER, r, rot=(0, 0.2, 0))


STEPS = [("scrap-pipe posts", step_posts), ("cork boards to pin drawings on", step_cork),
         ("teal shelves on brackets", step_shelves), ("crossbar and sign board", step_crossbar_and_sign),
         ("clip lamp, pencils and pins", step_props)]


# ------------------------------------------------------------------ scene
def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def merge_by_material():
    """One mesh per material (modifiers applied), so the page has few draw calls."""
    dg = bpy.context.evaluated_depsgraph_get()
    root = ROOT["rack"]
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
        me = bpy.data.meshes.new("Rack" + name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(MATS[name])
        for o in objs:
            bpy.data.objects.remove(o, do_unlink=True)
        link(bpy.data.objects.new("Rack" + name, me), root, Vector((0, 0, 0)))


def export():
    merge_by_material()
    out = os.path.abspath(OUT)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_yup=True,
                              export_cameras=False, export_lights=False, export_extras=False,
                              export_texcoords=False)   # no textures, so no UVs: a smaller file
    tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print("Research rack exported: %s (%d KB, %d meshes, %d faces)" % (
        out, os.path.getsize(out) // 1024, sum(o.type == "MESH" for o in bpy.data.objects), tris))
    return out


def render_preview(path):
    scene = bpy.context.scene
    cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
    scene.collection.objects.link(cam)
    cam.location = (4.5, -9.0, 3.6)
    cam.rotation_euler = (Vector((0, 0, 2.2)) - cam.location).to_track_quat("-Z", "Y").to_euler()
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
    r3d.view_location = (0, 0, 2.2)
    r3d.view_distance = 11.0


def status(text):
    try:
        bpy.context.workspace.status_text_set(text)
    except Exception:
        pass
    print(text)


def start():
    clear()
    ROOT["rack"] = empty("ResearchRack", (0, 0, 0), None)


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
            status("His research rack is built and exported to %s. Drag with the middle mouse button to look around." % OUT)
            return None
        label, fn = todo.pop(0)
        status("Building his research rack: %s ..." % label)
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
