"""Build Bozo's greenhouse in Blender and export it as a small .glb.

His greenhouse next to the warehouse, built from spare panel glass (robot/garden.py). A proper
little glasshouse: a low base wall of scrap blocks, a teal frame with a pitched glass roof, a
glass door on the side facing his garden spot (+x), a roof vent propped open, a purple grow
light, a potting table, a shelf of seedlings, and an ice-melt water tank fed by the gutter.
Watch it being built:

    /Applications/Blender.app/Contents/MacOS/Blender --factory-startup \\
        --python tools/greenhouse_model.py -- web/models/greenhouse.glb --watch

Or without a window, optionally with a preview render:

    /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \\
        --python tools/greenhouse_model.py -- web/models/greenhouse.glb --preview /tmp/greenhouse.png

Made only from code, no images. Units are the greenhouse's three.js units (y up, front +z,
centred on the floor), matching web/world.js: walls within x -1.6..1.6 and z -1.2..1.2, and
the potting table top at y 0.84, where the page puts his six pots (the page still grows the
plants and tips the watering can). "Glass" and "GrowLight" stay separate meshes for the page.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.environ.get("GREENHOUSE_OUT") or next((a for a in argv if not a.startswith("--") and not a.endswith(".png")),
                                          "web/models/greenhouse.glb")
WATCH = "--watch" in argv and not bpy.app.background
PREVIEW = os.environ.get("GREENHOUSE_PREVIEW") or (argv[argv.index("--preview") + 1] if "--preview" in argv else "")
KEEP = {"Glass", "GrowLight"}     # node names the page looks for: never merged away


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
TEAL = mat("Frame", "#3f8f86", 0.3, 0.5)           # his colour, as on the research rack and the can
TEAL_DARK = mat("FrameDark", "#2f6f68", 0.3, 0.55)
GLASS = mat("Glass", "#cfe8ee", 0.1, 0.1)          # the page swaps in its own see-through glass
GLASS.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.25   # see-through in Blender too
GLASS.surface_render_method = "BLENDED"
BLOCK = mat("Blocks", "#9a6a52", 0.0, 0.95)        # scrap blocks, sand-stained
SLAB = mat("Slab", "#7b7d7c", 0.0, 0.9)
STEEL = mat("Steel", "#8b8f94", 0.6, 0.4)
RUST = mat("Rust", "#8f4a26", 0.1, 0.95)
WOOD = mat("Table", "#6d5a48", 0.0, 0.8)
LEG = mat("TableLeg", "#4b4038", 0.0, 0.8)
POT = mat("Pot", "#a9583a", 0.0, 0.85)
SOIL = mat("Soil", "#4a2c1c", 0.0, 1.0)
LEAF = mat("Seedling", "#5fae55", 0.0, 0.7)
SACK = mat("Sack", "#c9a46a", 0.0, 0.95)
TANK = mat("Tank", "#d6cfc4", 0.2, 0.6)
GROW = mat("GrowLight", "#c77dff", 0.0, 0.3, glow=3.0)
TAPE = mat("Tape", "#e3c86a", 0.0, 0.8)
SAND = mat("Sand", "#b4592f", 0.0, 0.9)
BOARD = mat("SignBoard", "#e9dcc0", 0.0, 0.8)

ROOT = {}
HX, HZ = 1.6, 1.2            # wall lines (posts' centres)
BASE, EAVE, RIDGE = 0.45, 2.3, 3.0
DOOR = 0.45                  # half-width of the door on the +x side
SLOPE = math.atan2(RIDGE - EAVE, HZ)
RAFTER = math.hypot(RIDGE - EAVE, HZ)


# ------------------------------------------------------------------ steps
def step_base():
    r = ROOT["gh"]
    box("FloorSlab", (3.5, 0.06, 2.7), (0, 0.03, 0), SLAB, r)
    for z in (-HZ, HZ):
        box("BaseWall", (2 * HX + 0.12, BASE, 0.14), (0, BASE / 2, z), BLOCK, r, bevel=0.01)
    box("BaseWall", (0.14, BASE, 2 * HZ), (-HX, BASE / 2, 0), BLOCK, r, bevel=0.01)
    for s in (-1, 1):   # the door side: wall either side of the opening
        ln = HZ - DOOR
        box("BaseWall", (0.14, BASE, ln), (HX, BASE / 2, s * (DOOR + ln / 2)), BLOCK, r, bevel=0.01)
    for i in range(9):   # mortar lines, a bit uneven
        x = -HX + 0.2 + i * 0.36
        for z in (-HZ - 0.072, HZ + 0.072):
            box("Mortar", (0.02, BASE - 0.04, 0.005), (x + (i % 2) * 0.05, BASE / 2, z), SLAB, r)


def step_frame():
    r = ROOT["gh"]
    posts = [(x, z) for x in (-HX, -0.53, 0.53, HX) for z in (-HZ, HZ)] + [(-HX, 0), (HX, -DOOR), (HX, DOOR)]
    for i, (x, z) in enumerate(posts):
        box("Post%d" % i, (0.08, EAVE - BASE, 0.08), (x, (EAVE + BASE) / 2, z), TEAL, r)
    for z in (-HZ, HZ):
        box("Eave", (2 * HX + 0.16, 0.1, 0.1), (0, EAVE, z), TEAL_DARK, r)
        box("Sill", (2 * HX + 0.08, 0.06, 0.12), (0, BASE + 0.03, z), TEAL_DARK, r)
        box("Rail", (2 * HX, 0.04, 0.05), (0, 1.4, z), TEAL, r)
    for x in (-HX, HX):
        box("SideTop", (0.1, 0.1, 2 * HZ), (x, EAVE, 0), TEAL_DARK, r)
    box("Sill", (0.12, 0.06, 2 * HZ), (-HX, BASE + 0.03, 0), TEAL_DARK, r)
    box("Rail", (0.05, 0.04, 2 * HZ), (-HX, 1.4, 0), TEAL, r)
    box("DoorHeader", (0.1, 0.08, 2 * DOOR + 0.08), (HX, 2.0, 0), TEAL, r)


def step_roof_frame():
    r = ROOT["gh"]
    box("Ridge", (2 * HX + 0.3, 0.1, 0.1), (0, RIDGE, 0), TEAL_DARK, r)
    for x in (-HX, -0.8, 0, 0.8, HX):
        for s in (-1, 1):
            box("Rafter", (0.06, 0.07, RAFTER + 0.1), (x, (EAVE + RIDGE) / 2, s * HZ / 2), TEAL, r, rot=(s * SLOPE, 0, 0))
    # a little ball on each end of the ridge, like a proper glasshouse
    for x in (-HX - 0.15, HX + 0.15):
        ball("Finial", 0.07, (x, RIDGE + 0.06, 0), TEAL_DARK, r)
    # gutter along the back, with a downpipe to the water tank
    cyl("Gutter", 0.06, 2 * HX + 0.3, (0, EAVE - 0.04, -HZ - 0.12), STEEL, r, axis="x")
    cyl("Downpipe", 0.035, EAVE - 0.9, (-HX - 0.12, (EAVE + 0.9) / 2, -HZ - 0.12), STEEL, r)
    cyl("PipeElbow", 0.035, 0.45, (-HX - 0.3, 0.92, -HZ - 0.12), STEEL, r, axis="x")


def step_glass():
    r = ROOT["gh"]
    h = EAVE - BASE - 0.06
    for z in (-HZ, HZ):
        box("Glass", (2 * HX - 0.04, h, 0.02), (0, BASE + 0.06 + h / 2, z), GLASS, r)
    box("Glass", (0.02, h, 2 * HZ - 0.04), (-HX, BASE + 0.06 + h / 2, 0), GLASS, r)
    for s in (-1, 1):
        ln = HZ - DOOR - 0.04
        box("Glass", (0.02, h, ln), (HX, BASE + 0.06 + h / 2, s * (DOOR + 0.02 + ln / 2)), GLASS, r)
    box("Glass", (0.02, EAVE - 2.04, 2 * DOOR), (HX, (EAVE + 2.04) / 2, 0), GLASS, r)    # over the door
    for s in (-1, 1):   # the two roof slopes (the front one has the vent cut out of it)
        if s < 0:
            box("Glass", (2 * HX + 0.1, 0.02, RAFTER), (0, (EAVE + RIDGE) / 2 + 0.04, s * HZ / 2), GLASS, r, rot=(s * SLOPE, 0, 0))
        else:
            for x0, x1 in ((-HX - 0.05, -0.8), (0, HX + 0.05)):
                box("Glass", (x1 - x0, 0.02, RAFTER), ((x0 + x1) / 2, (EAVE + RIDGE) / 2 + 0.04, HZ / 2), GLASS, r, rot=(SLOPE, 0, 0))
    for x in (-HX, HX):   # gable triangles
        prism("Glass", [(-HZ, EAVE), (HZ, EAVE), (0, RIDGE - 0.02)], 0.02, (x, 0, 0), GLASS, r, rot=(0, 0, math.pi / 2))


def step_door_and_vent():
    r = ROOT["gh"]
    door = empty("Door", (HX, 0, DOOR), r)      # hinge on the front door post, swung open outwards
    door.rotation_euler = (0, 0, math.radians(-70))
    dw, dh = 2 * DOOR - 0.04, 2.0 - 0.06
    for z in (0.03, dw - 0.03):
        box("DoorStile", (0.05, dh, 0.05), (0, 0.06 + dh / 2, -z), TEAL, door)
    for y in (0.08, 1.0, 1.97):
        box("DoorRail", (0.05, 0.05, dw), (0, y, -dw / 2), TEAL, door)
    box("Glass", (0.015, dh - 0.12, dw - 0.06), (0, 0.06 + dh / 2, -dw / 2), GLASS, door)
    ball("Handle", 0.035, (0.05, 1.0, -dw + 0.1), STEEL, door)
    # the roof vent, propped open on a stay
    vent = empty("Vent", (-0.4, RIDGE - 0.02, 0.02), r)
    vent.rotation_euler = (SLOPE - math.radians(28), 0, 0)
    box("VentFrame", (0.8, 0.05, 0.05), (0, 0, RAFTER - 0.05), TEAL, vent)
    for x in (-0.39, 0.39):
        box("VentSide", (0.04, 0.05, RAFTER - 0.1), (x, 0, (RAFTER - 0.1) / 2), TEAL, vent)
    box("Glass", (0.76, 0.02, RAFTER - 0.12), (0, 0.01, (RAFTER - 0.1) / 2), GLASS, vent)
    cyl("VentStay", 0.012, 0.5, (-0.4, EAVE + 0.45, 0.85), STEEL, r, rot=(-0.5, 0, 0))


def step_inside():
    r = ROOT["gh"]
    # the potting table, same place and height as the page's (his six pots sit on it)
    box("TableTop", (2.8, 0.08, 1.6), (-0.15, 0.8, 0), WOOD, r, bevel=0.01)
    for x in (-1.45, 1.15):
        for z in (-0.7, 0.7):
            box("TableLeg", (0.07, 0.76, 0.07), (x, 0.38, z), LEG, r)
    box("LowerShelf", (2.6, 0.04, 1.4), (-0.15, 0.25, 0), WOOD, r)
    ball("SoilSack", 0.28, (-0.9, 0.48, 0.1), SACK, r, squash=(1.3, 0.75, 1.0), segs=10)
    box("SeedTray", (0.6, 0.08, 0.35), (0.3, 0.31, 0.2), POT, r)
    box("TraySoil", (0.56, 0.02, 0.31), (0.3, 0.355, 0.2), SOIL, r)
    for i in range(6):
        ball("Sprout", 0.035, (0.1 + (i % 3) * 0.18, 0.39, 0.12 + (i // 3) * 0.16), LEAF, r, squash=(1, 0.6, 1.4), segs=6)
    # a shelf of seedlings on the back wall
    box("BackShelf", (2.2, 0.04, 0.28), (-0.3, 1.72, -HZ + 0.18), WOOD, r)
    for x in (-1.25, 0.65):
        prism("ShelfBracket", [(0, 0), (0.22, 0), (0, -0.22)], 0.03, (x, 1.7, -HZ + 0.05), STEEL, r, rot=(0, 0, -math.pi / 2))
    for i, x in enumerate((-1.1, -0.65, -0.2, 0.25)):
        cyl("SmallPot", 0.08, 0.14, (x, 1.81, -HZ + 0.18), POT, r, r2=0.1, segs=10)
        for k in range(2):
            ball("Seedling", 0.05, (x + (k - 0.5) * 0.05, 1.93 + k * 0.03, -HZ + 0.18), LEAF, r, squash=(1, 0.6, 1.3), segs=6)
    # the grow light, hanging from the ridge on two chains
    for x in (-0.9, 0.6):
        cyl("Chain", 0.008, 0.5, (x, RIDGE - 0.3, 0), STEEL, r)
    box("LampBar", (1.8, 0.06, 0.16), (-0.15, RIDGE - 0.58, 0), STEEL, r)
    box("GrowLight", (1.7, 0.02, 0.12), (-0.15, RIDGE - 0.62, 0), GROW, r)
    # a hose coiled on a hook by the door
    ring("Hose", 0.18, 0.025, (HX - 0.12, 1.1, -DOOR - 0.35), mat("Hose", "#3f7a4a", 0.0, 0.6), r, axis="x")


def step_outside():
    r = ROOT["gh"]
    # an ice-melt water tank by the back corner, fed by the gutter
    tx, tz = -HX - 0.55, -HZ + 0.1
    for dx, dz in ((-0.25, -0.25), (0.25, -0.25), (-0.25, 0.25), (0.25, 0.25)):
        box("TankLeg", (0.05, 0.4, 0.05), (tx + dx, 0.2, tz + dz), STEEL, r)
    cyl("Tank", 0.38, 0.9, (tx, 0.85, tz), TANK, r, segs=18)
    cyl("TankLid", 0.4, 0.06, (tx, 1.33, tz), TEAL_DARK, r, segs=18)
    for y in (0.6, 1.1):
        cyl("TankBand", 0.39, 0.04, (tx, y, tz), RUST, r, segs=18)
    cyl("Tap", 0.03, 0.18, (tx + 0.42, 0.55, tz), STEEL, r, axis="x")
    # a hand-painted sign over the door (the page writes the words on it)
    box("SignBoard", (0.06, 0.32, 1.1), (HX + 0.09, EAVE + 0.28, 0), BOARD, r, rot=(0.03, 0, 0))
    box("SignEdge", (0.04, 0.38, 1.18), (HX + 0.06, EAVE + 0.28, 0), TEAL_DARK, r, rot=(0.03, 0, 0))
    # a weather vane on the ridge: a little leaf on a pin
    cyl("VanePin", 0.012, 0.4, (HX + 0.15, RIDGE + 0.3, 0), STEEL, r)
    prism("VaneLeaf", [(-0.2, 0), (0, 0.07), (0.15, 0), (0, -0.07)], 0.01, (HX + 0.15, RIDGE + 0.45, 0), TEAL, r)


def step_wear():
    r = ROOT["gh"]
    # a cracked pane, taped up
    for a in (0.6, -0.6):
        box("Tape", (0.45, 0.04, 0.005), (0.9, 1.0, HZ + 0.015), TAPE, r, rot=(0, -a, 0))
    for x, y in ((-1.2, 0.3), (0.2, 0.18), (1.1, 0.35)):   # rust spots on the base wall's frame
        box("RustSpot", (0.12, 0.05, 0.01), (x, BASE + 0.03, HZ + 0.065), RUST, r)
    # sand drifted against the walls
    ball("Drift", 0.5, (-HX - 0.1, 0.0, 0.5), SAND, r, squash=(0.6, 0.35, 1.8), segs=10)
    ball("Drift", 0.45, (0.6, 0.0, -HZ - 0.1), SAND, r, squash=(1.8, 0.3, 0.6), segs=10)


STEPS = [("floor slab and base wall", step_base), ("teal frame", step_frame),
         ("roof frame, gutter and downpipe", step_roof_frame), ("glass", step_glass),
         ("door and roof vent", step_door_and_vent), ("potting table, seedlings and grow light", step_inside),
         ("water tank and sign", step_outside), ("tape, rust and sand", step_wear)]


# ------------------------------------------------------------------ scene
def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def merge_by_material():
    """One mesh per material (modifiers applied), so the page has few draw calls."""
    dg = bpy.context.evaluated_depsgraph_get()
    root = ROOT["gh"]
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
        me = bpy.data.meshes.new("Greenhouse" + name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(MATS[name])
        for o in objs:
            bpy.data.objects.remove(o, do_unlink=True)
        link(bpy.data.objects.new("Greenhouse" + name, me), root, Vector((0, 0, 0)))


def export():
    merge_by_material()
    out = os.path.abspath(OUT)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_yup=True,
                              export_cameras=False, export_lights=False, export_extras=False,
                              export_texcoords=False)   # no textures, so no UVs: a smaller file
    tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print("Greenhouse exported: %s (%d KB, %d meshes, %d faces)" % (
        out, os.path.getsize(out) // 1024, sum(o.type == "MESH" for o in bpy.data.objects), tris))
    return out


def render_preview(path):
    scene = bpy.context.scene
    cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
    scene.collection.objects.link(cam)
    cam.location = (6.5, -6.5, 3.4)
    cam.rotation_euler = (Vector((0, 0, 1.3)) - cam.location).to_track_quat("-Z", "Y").to_euler()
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
    r3d.view_location = (0, 0, 1.4)
    r3d.view_distance = 9.0


def status(text):
    try:
        bpy.context.workspace.status_text_set(text)
    except Exception:
        pass
    print(text)


def start():
    clear()
    ROOT["gh"] = empty("Greenhouse", (0, 0, 0), None)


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
            status("His greenhouse is built and exported to %s. Drag with the middle mouse button to look around." % OUT)
            return None
        label, fn = todo.pop(0)
        status("Building his greenhouse: %s ..." % label)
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

