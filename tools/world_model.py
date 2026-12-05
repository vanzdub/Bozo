"""Build Bozo's whole world as one Blender project (.blend) you can open and edit by hand.

Everything in the 3D page (web/world.js) is here at real scale (1 unit = 1 metre): the dunes,
the warehouse with its racks and work spots, his research rack, the outside base (solar panel,
antenna, workbench, shelf), the things he owns once a wish is granted, the Tim Bolts kiosk,
his greenhouse, Sprocket's Fix-It Booth, Nimbus's weather station, and the characters: Bozo,
Pip, Nimbus and a frostbot. Bozo, the kiosk and the research rack are built by their own
scripts (tools/bozo_model.py, kiosk_model.py, research_rack_model.py), so they match the
.glb models the page loads, but here every part stays a separate, named object.

Build the .blend (a minute or so, no window):

    /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
        --python tools/world_model.py -- blender/bozo_world.blend

Add preview renders (slower, Cycles):

    ... --python tools/world_model.py -- blender/bozo_world.blend --previews blender/previews

How it is organised:
  * One collection per area (Ground & Sky, Warehouse, Outside Base, Belongings, Tim Bolts
    Kiosk, Greenhouse, Fix-It Booth, Weather Station, Characters, Cameras & Lights,
    Game Spots). Hide or isolate an area with the eye / checkbox in the Outliner.
  * Each building or prop has an Empty at its foot (named like "Greenhouse"); move or rotate
    that and everything in it follows. Parts are children of it, with readable names.
  * Materials are shared and named for what they are ("Warehouse Wall", "Kiosk Teal", ...):
    change one and every part using it changes.
  * Game Spots are Empties where Bozo stands for each action (SPOTS in web/world.js).

Positions come from web/world.js (three.js: y up, front +z) and are converted to Blender
(z up, front -y). This file does not change the game: the page still uses its own code and
the three .glb models. Made only from code, no images.
"""
import json
import math
import os
import sys

import bpy  # noqa: I001  (bpy first: as a Python module it brings bmesh with it)
import bmesh
from mathutils import Euler, Matrix, Vector

HERE = os.environ.get("BOZO_TOOLS") or os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = next((a for a in argv if a.endswith(".blend")), os.path.join(HERE, "..", "blender", "bozo_world.blend"))
PREVIEWS = argv[argv.index("--previews") + 1] if "--previews" in argv else ""
SAMPLES = int(argv[argv.index("--samples") + 1]) if "--samples" in argv else 48
PLAIN = "--plain" in argv     # the old flat colours, without tools/realism.py's surfaces

# three.js space -> Blender space: (x, y, z) -> (x, -z, y)
C = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
CI = C.inverted()


def P(x, y, z):
    return Vector((x, -z, y))


def T(pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), m3=None):
    """A transform given in three.js terms (position, Euler XYZ rotation, scale), as a Blender matrix."""
    if m3 is None:
        m3 = (Matrix.Translation(Vector(pos)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
              @ Matrix.Diagonal(Vector(tuple(scale) + (1,))))
    return C @ m3 @ CI


def dune(x, z):
    """Ground height at three.js (x, z), as in web/world.js duneHeight()."""
    d = math.hypot(x, z)
    flat = min(1, max(0, (d - 30) / 25))
    return flat * (math.sin(x * 0.06) * 1.6 + math.cos(z * 0.05 + x * 0.02) * 2.2 + math.sin((x + z) * 0.11) * 0.6)


# ------------------------------------------------------------------ materials
MATS = {}


def srgb(hexcol):
    c = tuple(int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c) + (1.0,)


def mat(name, color, metal=0.0, rough=0.9, glow=0.0, alpha=1.0):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    lin = srgb(color)
    bsdf.inputs["Base Color"].default_value = lin
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    if glow:
        bsdf.inputs["Emission Color"].default_value = lin
        bsdf.inputs["Emission Strength"].default_value = glow
    if alpha < 1:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
        else:
            m.blend_method = "BLEND"
    m.diffuse_color = lin[:3] + (alpha,)
    MATS[name] = m
    return m


# ------------------------------------------------------------------ geometry builders (three.js shapes)
# Each builder fills a bmesh in three.js local coordinates; geo() converts it to Blender's.
def g_box(w, h, d):
    def b(bm):
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(w, h, d), verts=bm.verts)
    return b


def g_cyl(rt, rb, h, segs=16, open_end=False):
    """three.js CylinderGeometry / ConeGeometry: along y, radiusTop, radiusBottom."""
    def b(bm):
        bmesh.ops.create_cone(bm, cap_ends=not open_end, segments=segs, radius1=rb, radius2=rt, depth=h,
                              matrix=Matrix.Rotation(-math.pi / 2, 4, "X"))   # z axis -> three.js y
    return b


def g_sphere(r, w=16, h=12, phi0=0.0, phil=2 * math.pi, th0=0.0, thl=math.pi):
    """three.js SphereGeometry, including partial ones (the dish, the cups)."""
    def b(bm):
        closed = phil >= 2 * math.pi - 1e-6
        cols = w if closed else w + 1
        rows = []
        for iy in range(h + 1):
            th = th0 + thl * iy / h
            row = []
            for ix in range(cols):
                ph = phi0 + phil * ix / w
                row.append(bm.verts.new((-r * math.cos(ph) * math.sin(th), r * math.cos(th), r * math.sin(ph) * math.sin(th))))
            rows.append(row)
        for iy in range(h):
            for ix in range(w):
                a, b2 = rows[iy], rows[iy + 1]
                j = (ix + 1) % cols
                quad = [a[ix], a[j], b2[j], b2[ix]]
                if len({v.co.to_tuple(5) for v in quad}) >= 3:
                    try:
                        bm.faces.new(quad)
                    except ValueError:
                        pass
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    return b


def g_torus(R, t, rad=8, tub=12, arc=2 * math.pi):
    """three.js TorusGeometry: ring in the xy plane."""
    def b(bm):
        closed = arc >= 2 * math.pi - 1e-6
        n = tub if closed else tub + 1
        rows = []
        for i in range(n):
            u = arc * i / tub
            rows.append([bm.verts.new(((R + t * math.cos(v)) * math.cos(u), (R + t * math.cos(v)) * math.sin(u), t * math.sin(v)))
                         for v in (2 * math.pi * j / rad for j in range(rad))])
        for i in range(tub):
            a, b2 = rows[i], rows[(i + 1) % n]
            for j in range(rad):
                bm.faces.new((a[j], b2[j], b2[(j + 1) % rad], a[(j + 1) % rad]))
    return b


def g_plane(w, h):
    def b(bm):
        vs = [bm.verts.new((x * w / 2, y * h / 2, 0)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        bm.faces.new(vs)
    return b


def g_circle(r, segs=12):
    def b(bm):
        bm.faces.new([bm.verts.new((r * math.cos(a), r * math.sin(a), 0)) for a in (2 * math.pi * i / segs for i in range(segs))])
    return b


def g_rock(s):
    def b(bm):
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=s)
    return b


def fill(bm, build, m3=None):
    """Run a builder into its own bmesh, move it by a three.js matrix, then add it to bm."""
    tmp = bmesh.new()
    build(tmp)
    tmp.transform(C @ (m3 or Matrix.Identity(4)))
    me = bpy.data.meshes.new("_tmp")
    tmp.to_mesh(me)
    tmp.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)


# ------------------------------------------------------------------ objects and collections
COLL = {}


def coll(name, parent=None):
    if name in COLL:
        return COLL[name]
    if parent:
        coll(parent)
    c = bpy.data.collections.new(name)
    (COLL[parent] if parent else bpy.context.scene.collection).children.link(c)
    COLL[name] = c
    return c


CUR = {"coll": None}


def place(obj, parent, matrix, collection=None):
    (collection or CUR["coll"]).objects.link(obj)
    obj.parent = parent
    obj.matrix_basis = matrix
    return obj


def empty(name, pos=(0, 0, 0), rot=(0, 0, 0), parent=None, size=0.5, kind="PLAIN_AXES", collection=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = size
    e.empty_display_type = kind
    return place(e, parent, T(pos, rot), collection)


def mesh_obj(name, parts, material, parent=None, pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), smooth=False):
    """One object made of one or more pieces: parts = [(builder, three.js matrix or None), ...]."""
    bm = bmesh.new()
    for build, m3 in parts:
        fill(bm, build, m3)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = smooth
    me.materials.append(material)
    return place(bpy.data.objects.new(name, me), parent, T(pos, rot, scale))


def obj(name, build, material, pos=(0, 0, 0), parent=None, rot=(0, 0, 0), scale=(1, 1, 1), smooth=False):
    return mesh_obj(name, [(build, None)], material, parent, pos, rot, scale, smooth)


def M3(pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    return (Matrix.Translation(Vector(pos)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal(Vector(tuple(scale) + (1,))))


def text(name, body, size, pos, parent, material, rot=(0, 0, 0), extrude=0.01):
    """Editable 3D text, facing +z in three.js terms (towards the viewer of a sign)."""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.extrude = extrude
    cu.materials.append(material)
    o = bpy.data.objects.new(name, cu)
    return place(o, parent, T(pos, rot) @ Matrix.Rotation(math.pi / 2, 4, "X"))


def light(name, kind, power, color, pos, parent=None, radius=0.1, collection=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = power
    ld.color = srgb(color)[:3]
    if kind in ("POINT", "SPOT"):
        ld.shadow_soft_size = radius
    return place(bpy.data.objects.new(name, ld), parent, T(pos), collection)


# ------------------------------------------------------------------ the page's palette
SAND = mat("Mars Sand", "#b4592f")
ROCK = mat("Mars Rock", "#7d3c22")
WALL = mat("Warehouse Wall", "#8a8f93", 0.3, 0.7)
RIB = mat("Warehouse Rib", "#6d7377", 0.3, 0.7)
ROOF = mat("Warehouse Roof", "#4c5054", 0.3, 0.7)
FLOOR = mat("Concrete Floor", "#7b7d7c")
ORANGE = mat("Rack Beam Orange", "#c27c2c", 0.3, 0.6)
BEAM = mat("Dark Steel", "#3d4146", 0.4, 0.6)
HAZARD = mat("Hazard Yellow", "#d9b02b", 0.0, 0.6)
LINE = mat("Floor Paint Yellow", "#d9b02b", 0.0, 0.8)
SKY = mat("Skylight Glow", "#e8c9a8", 0.0, 0.5, glow=1.5)
RACK_BLUE = mat("Rack Upright Blue", "#2e5aa8", 0.3, 0.6)
DECK = mat("Rack Deck Wood", "#8a6b45")
CRATE = mat("Crate Wood", "#7a5a3a")
CRATE_GREEN = mat("Crate Green", "#5d6b4a")
SHADE = mat("Lamp Shade Green", "#2f3b33", 0.2, 0.6)
LAMPBULB = mat("Lamp Bulb Glow", "#ffe2b0", 0.0, 0.4, glow=6.0)
SIGN_RUST = mat("Sign Rust", "#3b3330")
SIGN_YELLOW = mat("Sign Yellow", "#f2c94c", 0.0, 0.5, glow=0.3)
CONSOLE_OFF = mat("Console Light Off", "#222222", 0.1, 0.5)
CONSOLE_ON = mat("Console Light On", "#3fdc6a", 0.0, 0.4, glow=4.0)
PAPER = mat("Paper", "#f4ead6")
EASEL_WOOD = mat("Easel Wood", "#7a4f2e")
TERMINAL = mat("Terminal Grey", "#3b4652", 0.3, 0.6)
SCREEN_GREEN = mat("Terminal Screen", "#06140d", 0.0, 0.3)
SCREEN_TEXT = mat("Terminal Text Glow", "#3dff8f", 0.0, 0.3, glow=3.0)
DESK_WOOD = mat("Desk Wood", "#6d5a48")
DESK_LEG = mat("Desk Leg", "#4b4038")
BEIGE = mat("Old Beige Plastic", "#d8cfbf", 0.0, 0.6)
BEIGE_KEYS = mat("Keyboard Beige", "#cfc6b6", 0.0, 0.6)
PC_SCREEN = mat("Computer Screen Glow", "#dfe6f0", 0.0, 0.3, glow=0.35)
LAMP_POLE = mat("Lamp Pole Grey", "#555555", 0.4, 0.5)
DESK_LAMP = mat("Desk Lamp Red", "#c05a32", 0.2, 0.5)
DOCK = mat("Charging Dock", "#3c3c44", 0.3, 0.5)
DOCK_GLOW = mat("Charging Dock Glow", "#2a6fb0", 0.0, 0.3, glow=3.0)
POLE = mat("Pole Grey", "#777777", 0.4, 0.5)
SOLAR = mat("Solar Panel", "#22345a", 0.4, 0.3)
SOLAR_LINE = mat("Solar Panel Lines", "#9fb3d6", 0.6, 0.3)
ANTENNA = mat("Antenna White", "#c7beb2", 0.3, 0.6)
BEACON = mat("Beacon Red Glow", "#ff4a5a", 0.0, 0.4, glow=5.0)
DISH = mat("Dish White", "#d6cfc4", 0.2, 0.6)
BENCH_IRON = mat("Bench Iron", "#888888", 0.6, 0.4)
RED_BOX = mat("Red Toolbox", "#aa3333", 0.2, 0.5)
STEEL = mat("Spare Steel", "#9aa0a6", 0.6, 0.4)
COPPER = mat("Spare Copper", "#b87333", 0.7, 0.4)
GUNMETAL = mat("Spare Gunmetal", "#6f7a80", 0.6, 0.4)
TARP = mat("Tarp Canvas", "#c9a46a")
TARP_STRAP = mat("Tarp Strap", "#5a4a32")
BATTERY = mat("Battery Case", "#2f3a40", 0.3, 0.6)
GAUGE = mat("Battery Gauge Glow", "#7fe08a", 0.0, 0.4, glow=3.0)
CABLE = mat("Cable Black", "#111111", 0.0, 0.6)
TERM_RED = mat("Terminal Red", "#e0455a", 0.1, 0.5)
BOX_GREEN = mat("Parts Box Green", "#4f6b3a")
BOX_LID = mat("Parts Box Lid", "#3c5230")
OIL_RED = mat("Oil Can Red", "#c0392b", 0.4, 0.5)
RADIO = mat("Radio Brown", "#5b4636", 0.1, 0.6)
SPEAKER = mat("Speaker Black", "#2a2a2a")
WIRE = mat("Wire Silver", "#cccccc", 0.7, 0.3)
LED_GREEN = mat("Green Light Glow", "#3fdc6a", 0.0, 0.4, glow=5.0)
PUP_BLUE = mat("Puppet Blue", "#2f5d8c")
PUP_FACE = mat("Puppet Face", "#f1dcc4")
PUP_RED = mat("Puppet Red", "#e0455a")
PUP_HAT = mat("Puppet Hat Yellow", "#f2c94c")
SCOPE_WHITE = mat("Telescope White", "#e8e2d4", 0.2, 0.5)
SCOPE_RING = mat("Telescope Ring", "#c05a32", 0.2, 0.5)
DICT_BLUE = mat("Dictionary Cover", "#2f3b6a")
BENCH2 = mat("Second Bench Wood", "#7a6a55")
SHELF2 = mat("Big Shelf Wood", "#7a6450")
BOOKS = [mat("Book %d" % (i + 1), c) for i, c in enumerate(["#8c2f39", "#2f5d8c", "#3f7a4a", "#b8862f", "#6b4a8c"])]
GH_FRAME = mat("Greenhouse Frame", "#8b8f94", 0.4, 0.5)
GH_GLASS = mat("Greenhouse Glass", "#cfe8ee", 0.1, 0.1, alpha=0.22)
POT = mat("Clay Pot", "#a9583a")
SOIL = mat("Soil", "#4a2c1c")
STEM = mat("Plant Stem", "#4f9a4a")
LEAF = mat("Leaf Green", "#5fae55")
FLOWER = mat("Flower Yellow", "#f2c94c")
FLOWER_PINK = mat("Flower Pink", "#e36a8f")
CAN_TEAL = mat("Watering Can Teal", "#3f8f86", 0.3, 0.5)
BOOTH = mat("Booth Blue Grey", "#5b6b7a", 0.3, 0.6)
BOOTH_DOOR = mat("Booth Door Dark", "#22262a", 0.2, 0.6)
CHROME = mat("Wrench Chrome", "#c7cbd0", 0.6, 0.3)
STATION = mat("Station White", "#d6cfc4", 0.1, 0.7)
STATION_ROOF = mat("Station Roof Red", "#7a3b2a")
INSTRUMENT = mat("Instrument Box White", "#f4f4f0", 0.0, 0.6)
CUPS = mat("Anemometer Cups", "#e0e0e0", 0.2, 0.5)
NB_BODY = mat("Nimbus Silver", "#d8dde2", 0.3, 0.5)
NB_DARK = mat("Nimbus Dark Blue", "#3a4a5a", 0.2, 0.6)
NB_VISOR = mat("Nimbus Visor Glow", "#7fd8ff", 0.0, 0.3, glow=3.0)
PIP_BODY = mat("Pip Body", "#9aa0a6", 0.35, 0.55)
PIP_DARK = mat("Pip Dark", "#6d7377", 0.3, 0.6)
PIP_ROTOR = mat("Pip Rotor", "#2f3133", 0.3, 0.6)
PIP_EYE = mat("Pip Eye Glow", "#7fe0ff", 0.0, 0.3, glow=4.0)
FROST = mat("Frost", "#eef2f5", 0.0, 0.95)
BOW = mat("Bow Tie Red", "#c0392b")
KIOSK_SIGN = mat("Kiosk Sign Teal", "#1f7a78", 0.15, 0.45)
KIOSK_CREAM_TEXT = mat("Kiosk Sign Cream", "#efe3c8", 0.0, 0.5, glow=0.3)
MENU_BOARD = mat("Menu Board", "#23282b")
EARTH = mat("Earth Glow", "#6fa8ff", 0.0, 0.5, glow=3.0)
SUN_DISC = mat("Sun Disc Glow", "#fff0d8", 0.0, 0.5, glow=8.0)
HOARD = {k: mat("Hoard " + k.title(), c) for k, c in {
    "bolt": "#b9c0c6", "marble": "#5fb3e6", "bottlecap": "#d0453a", "button": "#e3b341", "spring": "#9aa0a6",
    "toycar": "#d44f8f", "shell": "#f1dcc4", "key": "#c9a13b", "crayon": "#3f8fd2", "pebble": "#8a8079"}.items()}


# ------------------------------------------------------------------ ground and sky
def build_ground():
    CUR["coll"] = coll("Ground & Sky")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=120, y_segments=120, size=200)
    for v in bm.verts:
        x, y = v.co.x, v.co.y
        v.co.z = dune(x, -y)
    me = bpy.data.meshes.new("Ground")
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    me.materials.append(SAND)
    place(bpy.data.objects.new("Ground (dunes)", me), None, Matrix.Identity(4))

    CUR["coll"] = coll("Rocks", "Ground & Sky")
    n = 0
    for i in range(70):
        a, r = i * 2.39, 14 + ((i * 37) % 80)
        x, z = math.cos(a) * r, math.sin(a) * r
        if abs(x) < 24 and -54 < z < 0:
            continue
        if math.hypot(x + 28, z + 2) < 9:
            continue
        if math.hypot(x + 11, z - 2) < 5 or math.hypot(x - 33, z + 1) < 5 or math.hypot(x - 40, z - 24) < 6:
            continue
        s = 0.3 + ((i * 13) % 10) / 8
        n += 1
        obj("Rock %02d" % n, g_rock(s), ROCK, (x, dune(x, z) + s * 0.4, z), rot=(i, i * 2, 0))

    CUR["coll"] = coll("Ground & Sky")
    obj("Earth (night sky)", g_sphere(1.6, 16, 16), EARTH, (-120, 90, -200), smooth=True)
    obj("Sun disc", g_sphere(5, 16, 16), SUN_DISC, (120, 110, -220), smooth=True)


# ------------------------------------------------------------------ the warehouse
W = dict(x0=-20, x1=20, z0=-50, z1=-14, h=11, door=4.5, doorH=7)


def build_warehouse():
    CUR["coll"] = coll("Warehouse Shell", "Warehouse")
    root = empty("Warehouse", (0, 0, -32), size=2, kind="ARROWS")   # centre of the floor
    oz = -32
    x0, x1, z0, z1, h = W["x0"], W["x1"], W["z0"], W["z1"], W["h"]

    def wall(name, a, b, c, d, hh=h, y=0.0):
        obj(name, g_box(b - a, hh, d - c), WALL, ((a + b) / 2, y + hh / 2, (c + d) / 2 - oz), root)
    wall("Wall Back", x0, x1, z0, z0 + 0.4)
    wall("Wall Left", x0, x0 + 0.4, z0, z1)
    wall("Wall Right", x1 - 0.4, x1, z0, z1)
    wall("Wall Front Left", x0, -W["door"], z1 - 0.4, z1)
    wall("Wall Front Right", W["door"], x1, z1 - 0.4, z1)
    wall("Wall Above Door", -W["door"], W["door"], z1 - 0.4, z1, h - W["doorH"], W["doorH"])
    ribs = []
    z = z0 + 1
    while z < z1:
        ribs += [(g_box(0.12, h, 0.25), M3((x0 + 0.45, h / 2, z - oz))), (g_box(0.12, h, 0.25), M3((x1 - 0.45, h / 2, z - oz)))]
        z += 1.2
    x = x0 + 1
    while x < x1:
        ribs.append((g_box(0.25, h, 0.12), M3((x, h / 2, z0 + 0.45 - oz))))
        x += 1.2
    mesh_obj("Wall Ribs (corrugation)", ribs, RIB, root)
    obj("Door Drum (rolled-up door)", g_cyl(0.45, 0.45, W["door"] * 2 + 0.6, 12), BEAM, (0, W["doorH"] + 0.2, z1 - 0.8 - oz), root,
        rot=(0, 0, math.pi / 2), smooth=True)
    mesh_obj("Door Frame (yellow)", [(g_box(0.3, W["doorH"], 0.5), M3((s * (W["door"] + 0.15), W["doorH"] / 2, z1 - 0.2 - oz)))
                                     for s in (-1, 1)], HAZARD, root)
    obj("Roof", g_box(x1 - x0 + 1, 0.4, z1 - z0 + 1), ROOF, (0, h + 0.2, 0), root)
    beams, cols = [], []
    z = z0 + 3
    while z < z1:
        beams.append((g_box(x1 - x0, 0.6, 0.3), M3((0, h - 0.4, z - oz))))
        cols += [(g_box(0.4, h, 0.4), M3((xx, h / 2, z - oz))) for xx in (x0 + 0.8, x1 - 0.8)]
        z += 6
    mesh_obj("Ceiling Beams", beams, BEAM, root)
    mesh_obj("Steel Columns", cols, BEAM, root)
    sky = []
    z = z0 + 6
    while z < z1 - 2:
        sky.append((g_plane(3, 2.2), M3((0, h - 0.01, z - oz), (math.pi / 2, 0, 0))))
        z += 6
    mesh_obj("Skylights", sky, SKY, root)
    obj("Floor (concrete)", g_box(x1 - x0, 0.1, z1 - z0), FLOOR, (0, 0.05, 0), root)
    mesh_obj("Floor Aisle Lines", [(g_box(0.15, 0.02, 30), M3((x, 0.11, -33 - oz))) for x in (-12.6, -9.6, -4.4, 4.4, 9.6, 12.6)],
             LINE, root)
    sign = empty("Warehouse Sign", (0, 9.3, z1 + 0.02 - oz), parent=root, size=0.5)
    obj("Sign Board", g_box(7, 1.3, 0.04), SIGN_RUST, (0, 0, 0), sign)
    text("Sign Text WAREHOUSE 7", "WAREHOUSE  7", 0.75, (0, -0.02, 0.03), sign, SIGN_YELLOW)
    cons = empty("Console Lights (knowledge)", (-16, 6, z1 + 0.05 - oz), parent=root, size=0.3)
    mesh_obj("Console Lights On", [(g_box(0.3, 0.3, 0.1), M3((i * 0.6, 0, 0))) for i in range(5)], CONSOLE_ON, cons)
    mesh_obj("Console Lights Off", [(g_box(0.3, 0.3, 0.1), M3((i * 0.6, 0, 0))) for i in range(5, 12)], CONSOLE_OFF, cons)

    # hanging lamps (with real lights)
    CUR["coll"] = coll("Warehouse Lamps", "Warehouse")
    for x in (-13, 0, 13):
        for z in (-44, -34, -24):
            lamp = empty("Hanging Lamp %+d %+d" % (x, z), (x, h - 2.6, z - oz), parent=root, size=0.3)
            obj("Lamp Cord", g_cyl(0.02, 0.02, 2.5, 6), BEAM, (0, 1.35, 0), lamp)
            obj("Lamp Shade", g_cyl(0, 0.7, 0.5, 12, open_end=True), SHADE, (0, 0, 0), lamp, smooth=True)
            obj("Lamp Bulb", g_sphere(0.2, 8, 6), LAMPBULB, (0, -0.2, 0), lamp, smooth=True)
            light("Lamp Light", "POINT", 600, "#ffd9a0", (0, -0.45, 0), lamp, radius=0.2)

    # pallet racks: blue uprights, orange beams, rows run front to back
    CUR["coll"] = coll("Warehouse Racks", "Warehouse")
    BAY, BAYS, RZ0 = 3, 7, -44
    for name, rx in (("Rack A (left wall)", -17.8), ("Rack B", -7), ("Rack C", 7), ("Rack D (right wall)", 17.8)):
        ln, zc = BAY * BAYS, RZ0 + BAY * BAYS / 2
        r = empty(name, (rx, 0, zc - oz), parent=root, size=1, kind="CUBE")
        mesh_obj(name + " Uprights", [(g_box(0.12, 6, 0.12), M3((dx, 3, RZ0 + b * BAY - zc)))
                                      for b in range(BAYS + 1) for dx in (-0.6, 0.6)], RACK_BLUE, r)
        mesh_obj(name + " Beams", [(g_box(0.12, 0.18, ln), M3((dx, 0.4 + l * 1.9, 0))) for l in range(3) for dx in (-0.6, 0.6)],
                 ORANGE, r)
        mesh_obj(name + " Decks", [(g_box(1.2, 0.05, ln), M3((0, 0.5 + l * 1.9, 0))) for l in range(3)], DECK, r)
        for b in range(0, BAYS, 2):
            obj(name + " Crate", g_box(1, 0.6, 1.2), CRATE_GREEN if b % 4 == 0 else CRATE,
                (0, 0.77, RZ0 + b * BAY + 1.5 - zc), r)

    # work spots
    CUR["coll"] = coll("Warehouse Work Spots", "Warehouse")
    for i, (x, z, s) in enumerate(((-16, -18, 1.2), (-15, -19.5, 0.9), (16, -46, 1.4), (15.8, -17.5, 1))):
        obj("Loose Crate %d" % (i + 1), g_box(s, s, s), CRATE, (x, s / 2, z - oz), root)
    easel = empty("Easel (drawing spot)", (-12, 0, -17.5 - oz), parent=root)
    obj("Easel Canvas", g_box(1.6, 1.2, 0.08), PAPER, (0, 1.8, 0), easel, rot=(-0.15, 0, 0))
    mesh_obj("Easel Legs", [(g_box(0.08, 2.4, 0.08), M3((x, 1.2, 0.1))) for x in (-0.6, 0.6)], EASEL_WOOD, easel)

    term = empty("Old Terminal (lessons inbox)", (13, 0, -48.8 - oz), parent=root)
    obj("Terminal Base", g_box(1.8, 1.4, 0.8), TERMINAL, (0, 0.7, 0), term)
    obj("Terminal Monitor", g_box(1.8, 1.0, 0.3), TERMINAL, (0, 1.9, 0.05), term)
    obj("Terminal Screen", g_plane(1.4, 0.8), SCREEN_GREEN, (0, 1.9, 0.25), term)
    text("Terminal Screen Text", "INBOX EMPTY\nwaiting for lessons_", 0.12, (0, 1.9, 0.26), term, SCREEN_TEXT, extrude=0)

    desk = empty("Computer Desk (browsing)", (-4, 0, -48.6 - oz), parent=root)
    obj("Desk Top", g_box(2.6, 0.12, 1.2), DESK_WOOD, (0, 1.0, 0), desk)
    mesh_obj("Desk Legs", [(g_box(0.1, 1.0, 0.1), M3((x, 0.5, z))) for x, z in ((-1.2, -0.5), (1.2, -0.5), (-1.2, 0.5), (1.2, 0.5))],
             DESK_LEG, desk)
    obj("Old Beige Monitor", g_box(1.3, 1.0, 0.8), BEIGE, (0, 1.56, -0.1), desk)
    obj("Monitor Screen", g_plane(1.1, 0.82), PC_SCREEN, (0, 1.58, 0.31), desk)
    obj("Keyboard", g_box(1.1, 0.06, 0.35), BEIGE_KEYS, (0, 1.09, 0.35), desk)
    obj("Desk Lamp Pole", g_cyl(0.05, 0.05, 0.6, 6), LAMP_POLE, (1.0, 1.36, -0.2), desk)
    obj("Desk Lamp Shade", g_cyl(0, 0.2, 0.22, 10), DESK_LAMP, (1.0, 1.7, -0.15), desk, smooth=True)
    books = empty("Book Stack (wished-for books)", (-0.95, 1.06, 0.25), parent=desk, size=0.2)
    for i in range(3):
        obj("Book %d" % (i + 1), g_box(0.42 - (i % 2) * 0.04, 0.1, 0.3), BOOKS[i], (0, 0.05 + i * 0.105, 0), books,
            rot=(0, ((i * 37) % 7 - 3) * 0.06, 0))

    dock = empty("Charging Dock (sleep spot)", (-13, 0, -47.5 - oz), parent=root)
    obj("Dock Pad", g_cyl(1.3, 1.4, 0.2, 20), DOCK, (0, 0.1, 0), dock, smooth=True)
    obj("Dock Glow Ring", g_torus(1.1, 0.04, 6, 24), DOCK_GLOW, (0, 0.21, 0), dock, rot=(math.pi / 2, 0, 0))
    return root


# ------------------------------------------------------------------ the three modelled pieces (their own scripts)
def run_model_script(fname, key, root_name, prefix, parent, pos, rot=(0, 0, 0), scale=1.0, collection=None):
    """Build one of the existing model scripts' parts here, keeping every part separate."""
    path = os.path.join(HERE, fname)
    src = open(path).read()
    src = src[:src.rindex("\nif WATCH:")]
    before_o, before_m = set(bpy.data.objects), set(bpy.data.materials)
    ns = {"__name__": "world_part", "__file__": path}
    exec(compile(src, path, "exec"), ns)
    ns["ROOT"][key] = ns["empty"](root_name, (0, 0, 0), None)
    for _, fn in ns["STEPS"]:
        fn()
    for m in set(bpy.data.materials) - before_m:
        base = m.name.split(".")[0]
        m.name = "%s %s" % (prefix, base)
    new = set(bpy.data.objects) - before_o
    for o in new:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        collection.objects.link(o)
    root = ns["ROOT"][key]
    if scale != 1.0:   # bake the size in, so every part is at real scale with scale 1
        for o in root.children_recursive:
            o.location = o.location * scale
            if o.type == "MESH":
                o.data.transform(Matrix.Scale(scale, 4))
                for md in o.modifiers:
                    if md.type == "BEVEL":
                        md.width *= scale
    root.parent = parent
    root.matrix_basis = T(pos, rot)
    return root, ns


def build_research_rack(wh):
    c = coll("Research Rack", "Warehouse")
    root, _ = run_model_script("research_rack_model.py", "rack", "Research Rack", "Rack", wh, (3.1, 0, -49.25 + 32), collection=c)
    CUR["coll"] = c
    text("Rack Sign Text MY RESEARCH", "MY RESEARCH", 0.3, (0, 4.86, 0.09), root, mat("Rack Sign Ink", "#2f6f68"),
         rot=(0, 0, 0.03), extrude=0.004)
    text("Rack Sign Text small", "things I found myself", 0.1, (0, 4.66, 0.09), root, mat("Rack Sign Brown Ink", "#6d5a48"),
         rot=(0, 0, 0.03), extrude=0.002)
    # a few of his drawings pinned on the cork (the page draws the real ones)
    for i, (x, y) in enumerate(((-1.875, 1.13), (-0.625, 1.13), (0.625, 2.43), (1.875, 3.73))):
        obj("Pinned Drawing %d" % (i + 1), g_box(0.8, 0.6, 0.01), PAPER, (x, y, -0.12), root, rot=(0, 0, (i - 1.5) * 0.04))


def build_kiosk():
    c = coll("Tim Bolts Kiosk")
    s = 1.25    # the page shows the kiosk 1.25x bigger than its model units
    holder = empty("Tim Bolts Kiosk", (-28, 0, -2), (0, math.pi / 2, 0), size=2, kind="ARROWS", collection=c)
    root, _ = run_model_script("kiosk_model.py", "kiosk", "Kiosk Model", "Kiosk", holder, (0, 0, 0), scale=s, collection=c)
    CUR["coll"] = c
    sign = empty("Kiosk Sign", (-0.5 * s, 4.0 * s, 1.2 * s), parent=holder, size=0.3)
    for side, rz in (("Front", 0), ("Back", math.pi)):
        face = empty("Sign %s" % side, (0, 0, 0), (0, rz, 0), parent=sign, size=0.1)
        obj("Sign Panel %s" % side, g_box(3.6 * s, 0.9 * s, 0.02), KIOSK_SIGN, (0, 0, 0.02), face)
        text("Sign Text TIM BOLTS %s" % side, "TIM BOLTS", 0.5, (0.25, 0.08, 0.04), face, KIOSK_CREAM_TEXT)
        text("Sign Tagline %s" % side, "warm oil · Bolt Bits · since long ago", 0.16, (0.25, -0.33, 0.04), face, KIOSK_CREAM_TEXT,
             extrude=0.004)
    menu = empty("Menu Board", (2.0 * s, 1.9 * s, 2.03 * s), parent=holder, size=0.2)
    obj("Menu Board Panel", g_box(1.1 * s, 0.82 * s, 0.02), MENU_BOARD, (0, 0, 0), menu)
    text("Menu Text", "MENU\ndouble-double oil  3\nBolt Bits  2", 0.13, (0, 0.05, 0.015), menu, SIGN_YELLOW, extrude=0.003)
    obj("Open Light", g_sphere(0.12 * s, 10, 8), LED_GREEN, (-2.0 * s, 2.6 * s, 2.05 * s), holder, smooth=True)
    arm = empty("Serving Arm", (-0.9 * s, 2.3 * s, 1.7 * s), parent=holder, size=0.2)
    obj("Arm Rod", g_box(0.12 * s, 0.8 * s, 0.12 * s), mat("Kiosk Arm Steel", "#9aa0a6", 0.4, 0.5), (0, -0.4 * s, 0), arm)
    obj("Arm Hand", g_box(0.25 * s, 0.1 * s, 0.25 * s), PIP_DARK, (0, -0.82 * s, 0), arm)
    light("Kiosk Window Light", "POINT", 150, "#ffc27a", (0, 2.2 * s, 3 * s), holder, radius=0.3)


# ------------------------------------------------------------------ outside his base
def build_outside():
    CUR["coll"] = coll("Outside Base")
    panel = empty("Solar Panel (recharge spot)", (16, 0, -6), size=1)
    obj("Panel Post", g_box(0.2, 1.6, 0.2), POLE, (0, 0.8, 0), panel)
    obj("Panel", g_box(5, 0.12, 3), SOLAR, (0, 1.7, 0), panel, rot=(-0.5, 0, 0))
    mesh_obj("Panel Cell Lines", [(g_box(0.03, 0.02, 3), M3((x, 0.07, 0))) for x in (-1.5, -0.5, 0.5, 1.5)]
             + [(g_box(5, 0.02, 0.03), M3((0, 0.07, z))) for z in (-0.75, 0.75)], SOLAR_LINE, panel, pos=(0, 1.7, 0), rot=(-0.5, 0, 0))

    ant = empty("Antenna (he builds it, segment by segment)", (-17, 0, -8), size=1)
    shown = 4   # the page shows as many segments as he has built (hidden state); the rest are here, hidden
    for i in range(16):
        g = empty("Antenna Segment %02d" % (i + 1), (0, i * 1.4, 0), parent=ant, size=0.2)
        a = obj("Segment %02d Mast" % (i + 1), g_cyl(0.12, 0.15, 1.4, 6), ANTENNA, (0, 0.7, 0), g)
        b = obj("Segment %02d Crossbar" % (i + 1), g_box(1.4 - i * 0.05, 0.08, 0.08), ANTENNA, (0, 1.3, 0), g)
        if i >= shown:
            for o in (g, a, b):
                o.hide_viewport = o.hide_render = True
                o.hide_set(True)
    top = shown * 1.4 + 0.2
    obj("Beacon", g_sphere(0.25, 10, 10), BEACON, (0, top, 0), ant, smooth=True)
    obj("Dish", g_sphere(1.2, 16, 8, 0, 2 * math.pi, 0, math.pi / 2.6), DISH, (0, top - 1.2, 0), ant, rot=(math.pi * 0.7, 0, 0),
        smooth=True).modifiers.new("thickness", "SOLIDIFY").thickness = 0.04

    bench = empty("Workbench (tinker spot)", (24, 0, -10), size=1)
    obj("Bench Top", g_box(3, 0.15, 1.4), DESK_WOOD, (0, 1.1, 0), bench)
    mesh_obj("Bench Legs", [(g_box(0.15, 1.1, 1.2), M3((x, 0.55, 0))) for x in (-1.3, 1.3)], DESK_LEG, bench)
    obj("Iron Ring", g_torus(0.3, 0.1, 6, 12), BENCH_IRON, (-0.6, 1.3, 0), bench, smooth=True)
    obj("Red Toolbox", g_box(0.5, 0.3, 0.4), RED_BOX, (0.7, 1.33, 0), bench)
    sp = empty("Spare Parts (found in the sand)", (0, 1.28, 0.45), parent=bench, size=0.2)
    for i in range(6):
        g = [g_torus(0.12, 0.04, 6, 10), g_cyl(0.06, 0.06, 0.3, 6), g_box(0.2, 0.12, 0.2)][i % 3]
        obj("Spare Part %d" % (i + 1), g, [STEEL, COPPER, GUNMETAL][i % 3], (-1.2 + i * 0.45, 0, 0), sp, smooth=i % 3 != 2)

    shelf = empty("Hoard Shelf (things visitors left)", (24, 0, -12.6), size=1)
    mesh_obj("Shelf Boards", [(g_box(3, 0.08, 0.7), M3((0, y, 0))) for y in (0.5, 1.2, 1.9)], DESK_WOOD, shelf)
    mesh_obj("Shelf Sides", [(g_box(0.1, 2.1, 0.7), M3((x, 1.05, 0))) for x in (-1.45, 1.45)], DESK_LEG, shelf)
    look = {"bolt": 0, "marble": 1, "bottlecap": 2, "button": 2, "spring": 3, "toycar": 0, "shell": 1, "key": 3, "crayon": 3, "pebble": 1}
    items = ["bolt", "marble", "bottlecap", "key", "shell", "toycar", "button", "crayon", "pebble", "spring", "marble"]
    hd = empty("Hoard Items", (0, 0, 0), parent=shelf, size=0.2)
    for i, k in enumerate(items):
        g = [g_box(0.22, 0.16, 0.16), g_sphere(0.12, 10, 8), g_cyl(0.12, 0.12, 0.05, 12), g_cyl(0.04, 0.04, 0.3, 6)][look[k]]
        obj("Hoard %s" % k.title(), g, HOARD[k], (-1.2 + (i % 7) * 0.4, 0.62 + (i // 7) * 0.7, 0), hd, smooth=look[k] != 0)


# ------------------------------------------------------------------ his things (granted wishes)
def build_belongings():
    CUR["coll"] = coll("Belongings (granted wishes)")
    g = empty("Panel Cover (rolled up)", (19, 0, -5.2), size=0.5)
    obj("Tarp Roll", g_cyl(0.25, 0.25, 2.8, 10), TARP, (0, 0.27, 0), g, rot=(math.pi / 2, 0, 0), smooth=True)
    mesh_obj("Tarp Straps", [(g_torus(0.27, 0.04, 6, 12), M3((0, 0.27, z))) for z in (-0.9, 0.9)], TARP_STRAP, g, smooth=True)

    g = empty("Big Battery", (-10.6, 0, -48.4), size=0.5)
    obj("Battery Case", g_box(1.3, 1.1, 0.9), BATTERY, (0, 0.55, 0), g)
    obj("Battery Band", g_box(1.32, 0.15, 0.92), HAZARD, (0, 0.85, 0), g)
    obj("Terminal Minus", g_cyl(0.08, 0.08, 0.15, 8), CABLE, (-0.35, 1.17, 0), g, smooth=True)
    obj("Terminal Plus", g_cyl(0.08, 0.08, 0.15, 8), TERM_RED, (0.35, 1.17, 0), g, smooth=True)
    obj("Battery Gauge", g_plane(0.8, 0.18), GAUGE, (0, 0.45, 0.46), g)
    obj("Battery Cable", g_cyl(0.04, 0.04, 2.2, 6), CABLE, (-1.3, 0.05, 0.6), g, rot=(0, 0, math.pi / 2), smooth=True)

    g = empty("Box of Spare Parts", (21.9, 0, -9.6), size=0.5)
    obj("Parts Box", g_box(0.9, 0.5, 0.6), BOX_GREEN, (0, 0.25, 0), g)
    obj("Parts Box Lid (open)", g_box(0.92, 0.06, 0.62), BOX_LID, (0, 0.53, -0.18), g, rot=(-0.9, 0, 0))
    for i, (m, x) in enumerate(((STEEL, -0.2), (COPPER, 0.05), (GUNMETAL, 0.25))):
        obj("Parts Ring %d" % (i + 1), g_torus(0.08, 0.03, 6, 10), m, (x, 0.52, 0.05), g, smooth=True)

    g = empty("Oil Can", (25.25, 0, -10.35), size=0.3)
    obj("Can", g_cyl(0.16, 0.18, 0.4, 12), OIL_RED, (0, 1.38, 0), g, smooth=True)
    obj("Spout", g_cyl(0.02, 0.04, 0.4, 6), STEEL, (0.15, 1.65, 0), g, rot=(0, 0, -0.8), smooth=True)

    g = empty("Stronger Radio", (22.85, 0, -10.35), size=0.3)
    obj("Radio Box", g_box(0.6, 0.35, 0.3), RADIO, (0, 1.35, 0), g)
    obj("Radio Speaker", g_circle(0.11, 12), SPEAKER, (-0.13, 1.35, 0.16), g)
    obj("Radio Aerial", g_cyl(0.01, 0.01, 0.7, 4), WIRE, (0.22, 1.85, 0), g, rot=(0, 0, -0.3))
    obj("Radio Light", g_sphere(0.035, 6, 6), LED_GREEN, (0.16, 1.42, 0.16), g, smooth=True)

    g = empty("Puppet Friend (on a crate)", (-6.6, 0, 15.2), size=0.5)
    obj("Puppet Crate", g_box(0.7, 0.5, 0.7), CRATE, (0, 0.25, 0), g)
    obj("Puppet Body", g_cyl(0, 0.25, 0.55, 10), PUP_BLUE, (0, 0.78, 0), g, smooth=True)
    obj("Puppet Head", g_sphere(0.17, 12, 10), PUP_FACE, (0, 1.15, 0), g, smooth=True)
    obj("Puppet Nose", g_sphere(0.05, 8, 6), PUP_RED, (0, 1.13, 0.17), g, smooth=True)
    obj("Puppet Hat", g_cyl(0, 0.14, 0.35, 10), PUP_HAT, (0, 1.42, 0), g, rot=(0, 0, 0.25), smooth=True)
    obj("Puppet Pompom", g_sphere(0.05, 6, 6), PUP_RED, (-0.08, 1.6, 0), g, smooth=True)

    g = empty("Telescope (points where Earth rises)", (-9.6, 0, 13), size=0.5)
    apex, up = Vector((0, 1.45, 0)), Vector((0, 1, 0))
    for i, a in enumerate((0, 2.1, 4.2)):
        foot = Vector((math.cos(a) * 0.45, 0, math.sin(a) * 0.45))
        d = apex - foot
        m3 = Matrix.Translation(foot + d * 0.5) @ up.rotation_difference(d.normalized()).to_matrix().to_4x4()
        mesh_obj("Tripod Leg %d" % (i + 1), [(g_cyl(0.03, 0.03, d.length, 5), m3)], BEAM, g, smooth=True)
    tube_rot = up.rotation_difference(Vector((-0.45, 0.6, -0.65)).normalized()).to_euler("XYZ")
    tube = empty("Telescope Tube", tuple(apex), tuple(tube_rot), parent=g, size=0.2)
    obj("Tube", g_cyl(0.1, 0.13, 1.3, 12), SCOPE_WHITE, (0, 0.3, 0), tube, smooth=True)
    obj("Tube Ring", g_cyl(0.135, 0.135, 0.12, 12), SCOPE_RING, (0, 0.92, 0), tube, smooth=True)

    g = empty("Dictionary on a Stand", (1.5, 0, -40.6), size=0.5)
    obj("Stand Pole", g_cyl(0.05, 0.08, 1.1, 6), DESK_LEG, (0, 0.55, 0), g, smooth=True)
    obj("Stand Top", g_box(0.7, 0.05, 0.5), DESK_WOOD, (0, 1.12, 0), g, rot=(0.5, 0, 0))
    obj("Dictionary Cover", g_box(0.68, 0.05, 0.48), DICT_BLUE, (0, 1.14, 0), g, rot=(0.5, 0, 0))
    for i, x in enumerate((-0.17, 0.17)):
        obj("Dictionary Pages %d" % (i + 1), g_box(0.32, 0.08, 0.46), PAPER, (x, 1.18, 0.02), g, rot=(0.5, 0, -0.08 if i else 0.08))

    g = empty("Second Workbench (by the terminal)", (9.3, 0, -48.3), size=0.5)
    obj("Bench Top", g_box(2.6, 0.12, 1.1), BENCH2, (0, 1.0, 0), g)
    mesh_obj("Bench Legs", [(g_box(0.1, 1.0, 0.1), M3((x, 0.5, z))) for x, z in ((-1.2, -0.45), (1.2, -0.45), (-1.2, 0.45), (1.2, 0.45))],
             BEAM, g)
    for i, x in enumerate((-0.8, -0.2, 0.5)):
        obj("Lesson Sheet %d" % (i + 1), g_box(0.4, 0.01, 0.5), PAPER, (x, 1.07 + i * 0.005, (i - 1) * 0.12), g, rot=(0, (i - 1) * 0.3, 0))
    obj("Orange Toolbox", g_box(0.5, 0.25, 0.3), ORANGE, (1.0, 1.18, -0.3), g)

    g = empty("Bigger Shelf", (20.6, 0, -12.6), size=0.5)
    mesh_obj("Shelf Boards", [(g_box(3, 0.08, 0.7), M3((0, y, 0))) for y in (0.5, 1.2, 1.9, 2.6)], SHELF2, g)
    mesh_obj("Shelf Sides", [(g_box(0.1, 2.8, 0.7), M3((x, 1.4, 0))) for x in (-1.45, 1.45)], DESK_LEG, g)

    g = empty("Work Lamp (warehouse, at night)", (2.2, 0, -31.2), size=0.5)
    obj("Lamp Foot", g_cyl(0.35, 0.4, 0.1, 12), BEAM, (0, 0.05, 0), g, smooth=True)
    obj("Lamp Pole", g_cyl(0.04, 0.04, 3.2, 6), HAZARD, (0, 1.6, 0), g, smooth=True)
    obj("Lamp Arm", g_cyl(0.03, 0.03, 1.6, 6), HAZARD, (-0.7, 3.1, 0), g, rot=(0, 0, math.pi / 2.4), smooth=True)
    obj("Lamp Shade", g_cyl(0, 0.35, 0.4, 12, open_end=True), SHADE, (-1.4, 2.85, 0), g, smooth=True)
    obj("Lamp Bulb", g_sphere(0.12, 8, 6), LAMPBULB, (-1.4, 2.7, 0), g, smooth=True)


# ------------------------------------------------------------------ the new places (PR 24)
def gh_layout():
    """The greenhouse's sizes and places, shared with the page (web/gh_layout.js)."""
    for path in (os.path.join(HERE, "..", "web", "gh_layout.js"), os.path.join(HERE, "gh_layout.js")):
        if os.path.exists(path):
            src = open(path).read()
            return json.loads(src[src.index("{"):src.rindex("}") + 1])
    raise SystemExit("web/gh_layout.js not found (copy it next to this script)")


def build_greenhouse():
    CUR["coll"] = coll("Greenhouse")
    L = gh_layout()
    ox, oz = L["origin"]
    gh = empty("Greenhouse (life-support facility)", (ox, 0, oz), size=1.5, kind="ARROWS")
    run_model_script("greenhouse_model.py", "gh", "Greenhouse Model", "Greenhouse", gh, (0, 0, 0), collection=COLL["Greenhouse"])
    CUR["coll"] = COLL["Greenhouse"]
    a = L["airlock"]
    text("Sign Text BOZO'S GARDEN", "BOZO'S GARDEN", 0.2, (a["x1"] + 0.14, a["h"] - 0.06, 0), gh, mat("Garden Sign Ink", "#2f6f68"),
         rot=(0, math.pi / 2, 0), extrude=0.003)
    top = L["beds"][0]["top"]
    obj("Watering Can", g_cyl(0.14, 0.16, 0.3, 10), CAN_TEAL, (8.0, top + 0.15, 1.35), gh, smooth=True)
    plants = [("Sunflower", 1.1, FLOWER, 1.4), ("Radish", 0.3, None, 0), ("Cactus", 0.5, FLOWER_PINK, 0.8),
              ("Moss", 0.0, None, 0), ("Tomato", 0.7, FLOWER, 0.9), (None, 0, None, 0)]
    for i, (kind, tall, fl, fs) in enumerate(plants):
        px, pz = L["pots"][i]
        p = empty("Pot %d%s" % (i + 1, " (%s)" % kind if kind else " (empty)"), (px, top, pz), parent=gh, size=0.15)
        obj("Pot", g_cyl(0.2, 0.15, 0.3, 10), POT, (0, 0.15, 0), p, smooth=True)
        obj("Soil", g_cyl(0.18, 0.18, 0.02, 10), SOIL, (0, 0.29, 0), p, smooth=True)
        if not kind:
            continue
        if kind == "Moss":
            obj("Moss", g_sphere(0.17, 10, 6, th0=0, thl=math.pi / 2), LEAF, (0, 0.3, 0), p, scale=(1, 0.35, 1), smooth=True)
            continue
        obj("Stem", g_cyl(0.025, 0.03, tall, 6), STEM, (0, 0.3 + tall / 2, 0), p, smooth=True)
        leaf = mat("Cactus Green", "#4d8a5a") if kind == "Cactus" else LEAF
        for k in range(3):
            if 0.15 + k * 0.28 * tall < tall:
                obj("Leaf %d" % (k + 1), g_sphere(0.12, 8, 6), leaf,
                    (math.cos(k * 2.1) * 0.12, 0.3 + 0.15 + k * 0.28 * tall, math.sin(k * 2.1) * 0.12), p, scale=(1.1, 0.5, 1.5), smooth=True)
        if fl:
            obj("Flower", g_sphere(0.13, 10, 8), fl, (0, 0.3 + tall + 0.05, 0), p, scale=(fs,) * 3, smooth=True)


def build_booth():
    CUR["coll"] = coll("Fix-It Booth")
    b = empty("Sprocket's Fix-It Booth", (33, dune(33, -1), -1), size=1.5, kind="ARROWS")
    obj("Booth Body", g_box(2.6, 3.0, 2.6), BOOTH, (0, 1.5, 0), b)
    obj("Booth Roof", g_box(2.8, 0.2, 2.8), BEAM, (0, 3.1, 0), b)
    obj("Open Door (faces his base)", g_box(0.06, 2.2, 1.6), BOOTH_DOOR, (-1.31, 1.2, 0), b)
    w = empty("Wrench Sign (spins)", (0, 3.7, 0), parent=b, size=0.3)
    obj("Wrench Handle", g_box(0.25, 1.2, 0.12), CHROME, (0, 0, 0), w)
    obj("Wrench Jaw", g_torus(0.28, 0.1, 6, 12, math.pi * 1.5), CHROME, (0, 0.7, 0), w, smooth=True)
    obj("Open Light", g_sphere(0.12, 8, 8), LED_GREEN, (-1.35, 2.6, 0.9), b, smooth=True)
    arm = empty("Repair Arm", (-1.0, 2.2, 0), parent=b, size=0.2)
    obj("Arm", g_box(0.12, 0.12, 0.9), ORANGE, (0, 0, -0.45), arm)
    sign = empty("Booth Sign", (-1.33, 2.75, 0), (0, -math.pi / 2, 0), parent=b, size=0.2)
    obj("Sign Board", g_box(2.5, 0.47, 0.02), BOOTH_DOOR, (0, 0, -0.005), sign)
    text("Sign Text SPROCKET'S FIX-IT", "SPROCKET'S FIX-IT", 0.24, (0, 0, 0.01), sign, SIGN_YELLOW, extrude=0.005)
    light("Booth Lamp", "POINT", 60, "#9fe8b0", (-1.6, 2.6, 0.9), b, radius=0.1)


def build_station():
    CUR["coll"] = coll("Weather Station")
    s = empty("Nimbus's Weather Station", (40, dune(40, 24), 24), size=1.5, kind="ARROWS")
    obj("Station Hut", g_box(3, 2.2, 2.4), STATION, (0, 1.1, 0), s)
    obj("Station Roof", g_box(3.3, 0.15, 2.7), STATION_ROOF, (0, 2.3, 0), s)
    obj("Mast", g_cyl(0.07, 0.07, 6, 6), GH_FRAME, (2.2, 3, 0), s, smooth=True)
    vane = empty("Anemometer (spins)", (2.2, 6.1, 0), parent=s, size=0.3)
    for k in range(3):
        a = empty("Cup Arm %d" % (k + 1), (0, 0, 0), (0, k * 2.094, 0), parent=vane, size=0.1)
        obj("Arm", g_box(0.7, 0.04, 0.04), GH_FRAME, (0.35, 0, 0), a)
        obj("Cup", g_sphere(0.12, 8, 6, 0, math.pi), CUPS, (0.7, 0, 0), a, smooth=True).modifiers.new("thickness", "SOLIDIFY").thickness = 0.01
    obj("Instrument Box", g_box(0.6, 0.6, 0.6), INSTRUMENT, (-2.1, 0.9, 1.4), s)
    obj("Instrument Post", g_cyl(0.05, 0.05, 0.9, 6), GH_FRAME, (-2.1, 0.3, 1.4), s, smooth=True)


# ------------------------------------------------------------------ characters
def build_characters():
    c = coll("Characters")
    # Bozo, from tools/bozo_model.py, standing outside the warehouse door facing the yard
    holder = empty("BOZO (move me)", (2.5, 0, -8.5), (0, 0.35, 0), size=1.2, kind="ARROWS", collection=c)
    run_model_script("bozo_model.py", "bozo", "Bozo Model", "Bozo", holder, (0, 0, 0), collection=c)
    CUR["coll"] = c

    pip = empty("Pip (scrap drone)", (1.3, 2.7, -7.6), (0, 0.6, 0), size=0.4)
    obj("Pip Body", g_sphere(0.22, 14, 10), PIP_BODY, (0, 0, 0), pip, smooth=True)
    obj("Pip Belly", g_cyl(0.16, 0.2, 0.08, 12), PIP_DARK, (0, -0.17, 0), pip, smooth=True)
    obj("Pip Eye", g_sphere(0.07, 8, 8), PIP_EYE, (0, 0.03, 0.2), pip, smooth=True)
    mesh_obj("Pip Rotor Arms", [(g_box(0.28, 0.03, 0.04), M3((sx * 0.3, 0.09, 0))) for sx in (-1, 1)], PIP_DARK, pip)
    mesh_obj("Pip Rotors", [(g_box(0.4, 0.012, 0.05), M3((sx * 0.44, 0.13, 0), (0, sx * 0.5, 0))) for sx in (-1, 1)], PIP_ROTOR, pip)

    nx, nz = 37.2, 21.6
    nb = empty("Nimbus (neighbour)", (nx, dune(nx, nz), nz), (0, -2.3, 0), size=0.6)
    obj("Wheel Base", g_cyl(0.32, 0.4, 0.3, 12), NB_DARK, (0, 0.15, 0), nb, smooth=True)
    obj("Body", g_cyl(0.26, 0.3, 1.9, 12), NB_BODY, (0, 1.25, 0), nb, smooth=True)
    head = empty("Nimbus Head", (0, 2.4, 0), parent=nb, size=0.2)
    obj("Head", g_box(0.55, 0.38, 0.45), NB_BODY, (0, 0, 0), head)
    obj("Visor", g_box(0.46, 0.12, 0.05), NB_VISOR, (0, 0.03, 0.24), head)
    cups = empty("Head Anemometer", (0, 0.45, 0), parent=head, size=0.1)
    obj("Stalk", g_cyl(0.02, 0.02, 0.3, 6), GH_FRAME, (0, -0.15, 0), cups)
    for k in range(3):
        a = empty("Cup Arm %d" % (k + 1), (0, 0, 0), (0, k * 2.094, 0), parent=cups, size=0.05)
        obj("Arm", g_box(0.3, 0.02, 0.02), GH_FRAME, (0.15, 0, 0), a)
        obj("Cup", g_sphere(0.06, 6, 5, 0, math.pi), CUPS, (0.3, 0, 0), a, smooth=True)
    for sx, side in ((-1, "R"), (1, "L")):
        a = empty("Nimbus Arm_%s" % side, (sx * 0.32, 1.9, 0), parent=nb, size=0.1)
        obj("Arm", g_box(0.08, 0.8, 0.08), NB_BODY, (0, -0.4, 0), a)

    fb = empty("Frostbot (frosty mornings only)", (5.8, 0, -10.5), (0, -0.4, 0), size=0.4)
    obj("Frost Bottom", g_sphere(0.45, 12, 10), FROST, (0, 0.42, 0), fb, smooth=True)
    obj("Frost Head", g_sphere(0.3, 12, 10), FROST, (0, 1.05, 0), fb, smooth=True)
    obj("Rock Nose", g_cyl(0, 0.05, 0.2, 6), ROCK, (0, 1.05, 0.33), fb, rot=(math.pi / 2, 0, 0))
    obj("Bolt Bow Tie", g_box(0.28, 0.1, 0.06), BOW, (0, 0.78, 0.38), fb)


# ------------------------------------------------------------------ game spots, lights, cameras
SPOTS = {"recharge": (14, -3.5), "sleep": (-13, -47.5), "sort_racks": (0, -32), "draw": (-12, -18.6), "research": (13, -47.6),
         "browse": (-4, -47.1), "ponder": (0, -40), "wander": (24, 16), "watch_sky": (-8, 14), "tinker": (24, -8.5),
         "cafe": (-23.6, -2), "garden": (-14.5, 9), "visit": (36.6, 23.2), "repair_shop": (30.2, -1)}


def build_spots():
    c = coll("Game Spots (where Bozo goes)")
    for k, (x, z) in SPOTS.items():
        empty("Spot " + k, (x, dune(x, z), z), size=0.6, kind="SINGLE_ARROW", collection=c)
    c.hide_render = True


def look(cam, target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


CAMS = {   # name: (three.js position, three.js target, lens mm)
    "Cam 1 Overview": ((52, 34, 34), (2, 0, -12), 30),
    "Cam 2 Warehouse Inside": ((-2, 4.2, -15.5), (2, 2.2, -44), 22),
    "Cam 3 Bozo at the Door": ((7.4, 2.4, -2.2), (2.4, 1.4, -8.8), 40),
    "Cam 4 Tim Bolts Kiosk": ((-19, 3.6, -7.5), (-28, 2.4, -2), 32),
    "Cam 5 Greenhouse": ((-1, 6.5, 22), (-19, 1.5, 9), 30),
    "Cam 8 Greenhouse Inside": ((-11.6, 1.8, 9.2), (-26, 1.3, 8.4), 22),
    "Cam 6 Fix-It Booth and Station": ((21, 7, -13), (37, 1.5, 9), 30),
    "Cam 7 Back Wall (desk and rack)": ((1, 3.2, -40.5), (0, 2.2, -49), 26),
}


def build_lights_and_cameras():
    c = coll("Cameras & Lights")
    sd = bpy.data.lights.new("Sun", "SUN")
    sd.energy = 4.0
    sd.angle = math.radians(2)
    sd.color = srgb("#fff1dc")[:3]
    sun = bpy.data.objects.new("Sun", sd)
    c.objects.link(sun)
    sun.location = P(40, 60, 20)
    look(sun, (0, 0, 0))
    for name, (pos, tgt, lens) in CAMS.items():
        cd = bpy.data.cameras.new(name)
        cd.lens = lens
        cd.clip_end = 600
        cam = bpy.data.objects.new(name, cd)
        c.objects.link(cam)
        cam.location = P(*pos)
        look(cam, P(*tgt))
    bpy.context.scene.camera = bpy.data.objects["Cam 1 Overview"]

    world = bpy.data.worlds.new("Mars Sky") if not bpy.context.scene.world else bpy.context.scene.world
    world.name = "Mars Sky"
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Color"].default_value = srgb("#e2a98a")
    bg.inputs["Strength"].default_value = 0.9
    if not PLAIN:
        # butterscotch at the horizon, deeper and redder overhead, like the page's sky dome
        sd.energy = 5.0
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        nt.links.new(tc.outputs["Generated"], sep.inputs[0])
        nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
        cr = ramp.color_ramp
        cr.elements[0].position, cr.elements[0].color = 0.42, srgb("#7a4a36")
        cr.elements[1].position, cr.elements[1].color = 0.5, srgb("#e2a98a")
        top = cr.elements.new(0.85)
        top.color = srgb("#a5634a")
        nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.8
    # an evening version to try: set the world's colour to #16132b (the page's night sky)


def scene_setup():
    sc = bpy.context.scene
    sc.name = "Bozo's World"
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.render.engine = "CYCLES"
    sc.cycles.samples = SAMPLES
    sc.view_settings.look = "None"
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    sc.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in sc.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    sc["about"] = ("Bozo the Lost Robot's world, built by tools/world_model.py from web/world.js. "
                   "1 unit = 1 m. Move a building by its Empty. Cameras: Cam 1..8.")


STEPS = [("ground, rocks and sky", build_ground), ("the warehouse", None), ("his research rack", None),
         ("outside: solar panel, antenna, bench, shelf", build_outside), ("his belongings", build_belongings),
         ("Tim Bolts kiosk", build_kiosk), ("the greenhouse", build_greenhouse), ("Sprocket's Fix-It Booth", build_booth),
         ("Nimbus's weather station", build_station), ("Bozo, Pip, Nimbus and a frostbot", build_characters),
         ("game spots, sun and cameras", lambda: (build_spots(), build_lights_and_cameras())),
         ("near-realistic surfaces", lambda: dress_materials())]


def start():
    """Clear the default scene (keeps this script's palette) and set up units and render."""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.materials):
        if m.name not in MATS:
            bpy.data.materials.remove(m)
    scene_setup()


def run_step(i):
    label, fn = STEPS[i]
    if label == "the warehouse":
        STATE["wh"] = build_warehouse()
    elif label == "his research rack":
        build_research_rack(STATE["wh"])
    else:
        fn()
    return label


STATE = {}


def render_previews(folder):
    os.makedirs(folder, exist_ok=True)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = 1280, 800
    out = []
    for name in CAMS:
        sc.camera = bpy.data.objects[name]
        fn = os.path.join(folder, name.lower().replace(" ", "-").replace("(", "").replace(")", "") + ".png")
        sc.render.filepath = os.path.abspath(fn)
        bpy.ops.render.render(write_still=True)
        print("rendered", fn)
        out.append(fn)
    sc.camera = bpy.data.objects["Cam 1 Overview"]
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    return out


def save(path):
    out = os.path.abspath(path)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
    print("Bozo's world saved: %s (%d KB, %d objects, %d materials)" % (
        out, os.path.getsize(out) // 1024, len(bpy.data.objects), len(bpy.data.materials)))


def dress_materials():
    """Give every plain material its near-realistic surface (tools/realism.py)."""
    if PLAIN:
        return 0
    sys.path.insert(0, HERE)
    import realism
    n = realism.dress(bpy.data.materials)
    print("Realistic surfaces on %d materials" % n)
    return n


if "--" in sys.argv:
    start()
    for i in range(len(STEPS)):
        print("Building:", run_step(i))
    if PREVIEWS:
        render_previews(PREVIEWS)
    save(OUT)
