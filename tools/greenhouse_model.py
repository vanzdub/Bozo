"""Build Bozo's greenhouse in Blender and export it as a small .glb.

Since 2026-12-05 his greenhouse is a real little Mars life-support facility, big enough for him
and a visitor to walk in and work (robot/greenhouse.py runs its machines). An arched pressure
hull of glass on steel ribs, 18 m long and 9 m wide, on a base wall of regolith bags, entered
through an airlock. Inside: two raised grow beds and two hydroponic channels under grow lights,
and the machines that keep it alive: an oxygen maker (electrolysis), water recovery (ice hopper,
melter, filters, clear tank), an air handler (fan, dust filter, a duct along the ridge and a CO2
intake mast outside), a battery bank, a heater, a nutrient doser with the drip irrigation pump,
the grow-light driver, a pressure box by the airlock, two oxygen storage tanks and a control
console. Outside: a solar array and an ice drill with its sledge.

Every size and place comes from web/gh_layout.js, which the page reads too: the page adds what
moves (fan blades, bubbles, water and nutrient levels, gauge needles, status lamps, the heater's
glow, the battery bar, the console screen, the airlock doors and his plants).

Watch it being built:

    /Applications/Blender.app/Contents/MacOS/Blender --factory-startup \\
        --python tools/greenhouse_model.py -- web/models/greenhouse.glb --watch

Or without a window, optionally with a preview render:

    /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \\
        --python tools/greenhouse_model.py -- web/models/greenhouse.glb --preview /tmp/greenhouse.png

Made only from code, no images. Units are metres in the greenhouse's own three.js frame (y up,
+x toward the airlock, +z south), centred on the hull. "Glass" and "GrowLight" stay separate
meshes for the page.
"""
import json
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


def _layout():
    here = os.path.dirname(os.path.abspath(globals().get("__file__") or "tools/greenhouse_model.py"))
    for p in (os.path.join(here, "..", "web", "gh_layout.js"), os.path.join(here, "gh_layout.js"), "web/gh_layout.js"):
        if os.path.exists(p):
            s = open(p).read()
            return json.loads(s[s.index("{"):s.rindex("}") + 1])
    raise SystemExit("web/gh_layout.js not found (copy it next to this script)")


L = _layout()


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



def tube(name, pts, r, material, parent, segs=8):
    """A pipe through a list of three.js points (one cylinder per straight run, ball joints)."""
    for i in range(len(pts) - 1):
        a, b = Vector(P(*pts[i])), Vector(P(*pts[i + 1]))
        d = b - a
        ln = d.length
        if ln < 1e-4:
            continue

        def bl(bm, ln=ln):
            bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=ln)
        o = make(name, bl, (a + b) / 2, material, parent, smooth=True)
        o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    for p in pts[1:-1]:
        ball(name + "Joint", r * 1.15, p, material, parent, segs=8)


# ------------------------------------------------------------------ palette (the page's colours)
FRAME = mat("Frame", "#e8ebec", 0.5, 0.45)          # white-painted steel ribs
TEAL = mat("Trim", "#3f8f86", 0.3, 0.5)             # his colour: trims, the sign, stripes
GLASS = mat("Glass", "#cfe8ee", 0.1, 0.1)           # the page swaps in its own see-through glass
GLASS.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.25
GLASS.surface_render_method = "BLENDED"
BAGS = mat("RegolithBags", "#a8674a", 0.0, 0.95)    # bags filled with Mars dirt: shielding and weight
SLAB = mat("Slab", "#8a8c8b", 0.0, 0.9)
GRATE = mat("Grating", "#5d646a", 0.7, 0.45)
STEEL = mat("Steel", "#9aa0a6", 0.7, 0.35)
DARK = mat("DarkSteel", "#3a3f45", 0.5, 0.5)
WHITE = mat("WhitePanel", "#e9e6df", 0.1, 0.55)
ORANGE = mat("SafetyOrange", "#d9772b", 0.2, 0.55)
YELLOW = mat("Hazard", "#d9b02b", 0.2, 0.6)
BLUE = mat("PumpBlue", "#2e5aa8", 0.3, 0.45)
FILTER = mat("FilterBlue", "#5a8fc4", 0.2, 0.5)
COPPER = mat("Copper", "#b87333", 0.8, 0.35)
PVC = mat("PVC", "#f1f1ec", 0.0, 0.5)
HOSE = mat("DripLine", "#1d1f21", 0.0, 0.7)
BEDMAT = mat("BedFrame", "#c9ccce", 0.6, 0.4)
SOIL = mat("Soil", "#4a2c1c", 0.0, 1.0)
CELLS = mat("SolarCells", "#1c2b4a", 0.5, 0.25)
CELL_LINES = mat("CellLines", "#9aa7b8", 0.6, 0.4)
ICE = mat("Ice", "#dfeef5", 0.0, 0.25)
SAND = mat("Sand", "#b4592f", 0.0, 0.9)
FOIL = mat("DuctFoil", "#c7cbd0", 0.8, 0.3)
GROW = mat("GrowLight", "#c77dff", 0.0, 0.3, glow=3.0)
SCREEN = mat("ScreenBezel", "#22262a", 0.3, 0.5)
TANKWHITE = mat("TankWhite", "#f2f2ee", 0.3, 0.35)
GREEN = mat("OxygenGreen", "#3f9a5a", 0.2, 0.5)
RED = mat("HeaterRed", "#a8322a", 0.2, 0.5)
BOARD = mat("SignBoard", "#e9dcc0", 0.0, 0.8)

ROOT = {}
H = L["hull"]
X0, X1, HW, BASE, TOP = H["x0"], H["x1"], H["hw"], H["base"], H["top"]
A = L["airlock"]


def arch(theta):
    """Hull cross-section: theta 0 (south foot) .. pi (north foot) -> (z, y)."""
    return HW * math.cos(theta), BASE + (TOP - BASE) * math.sin(theta)


def arch_y(z):
    k = max(0.0, 1 - (z / HW) ** 2)
    return BASE + (TOP - BASE) * math.sqrt(k)


ARCH_N = 18


# ------------------------------------------------------------------ steps
def step_floor():
    r = ROOT["gh"]
    box("FloorSlab", (X1 - X0 + 0.6, 0.1, 2 * HW + 0.6), ((X0 + X1) / 2, 0.05, 0), SLAB, r)
    box("FloorSlab", (A["x1"] - A["x0"], 0.1, 2 * A["hw"]), ((A["x0"] + A["x1"]) / 2, 0.05, 0), SLAB, r)
    # a grated walkway down the middle, from the console to the airlock
    box("Walkway", (X1 - X0 - 1.6 + (A["x1"] - A["x0"]), 0.03, 1.6), ((X0 + 1.4 + A["x1"]) / 2, 0.115, 0), GRATE, r)
    for x in range(int(X0) + 2, int(A["x1"])):
        box("WalkwayRib", (0.04, 0.035, 1.6), (x + 0.5, 0.12, 0), DARK, r)
    # regolith bag base wall round the hull (the door gap at the east end)
    for z in (-HW, HW):
        box("BaseWall", (X1 - X0 + 0.4, BASE, 0.45), ((X0 + X1) / 2, BASE / 2, z), BAGS, r, bevel=0.06)
    box("BaseWall", (0.45, BASE, 2 * HW), (X0, BASE / 2, 0), BAGS, r, bevel=0.06)
    for s in (-1, 1):
        ln = HW - A["hw"]
        box("BaseWall", (0.45, BASE, ln), (X1, BASE / 2, s * (A["hw"] + ln / 2)), BAGS, r, bevel=0.06)
    for i in range(int((X1 - X0) / 0.9)):     # bag seams
        x = X0 + 0.45 + i * 0.9
        for z in (-HW - 0.23, HW + 0.23):
            box("BagSeam", (0.04, BASE - 0.08, 0.02), (x, BASE / 2, z), DARK, r)


def rib(bm, x, n_seg=16, half_w=0.06, half_d=0.08):
    """One steel rib: a rectangle swept along the arch (a single bent piece, no joints)."""
    rings = []
    for k in range(n_seg + 1):
        th = math.pi * k / n_seg
        z, y = arch(th)
        # outward normal of the ellipse at this point (in the z-y plane)
        nz, ny = math.cos(th) / HW, math.sin(th) / (TOP - BASE)
        ln = math.hypot(nz, ny)
        nz, ny = nz / ln, ny / ln
        ring = []
        for dx, dn in ((-half_w, -half_d), (half_w, -half_d), (half_w, half_d), (-half_w, half_d)):
            ring.append(bm.verts.new(P(x + dx, y + ny * dn, z + nz * dn)))
        rings.append(ring)
    for k in range(n_seg):
        a, b = rings[k], rings[k + 1]
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))


def step_ribs():
    r = ROOT["gh"]
    n = int(round((X1 - X0) / H["ribEvery"]))
    for i in range(n + 1):
        x = X0 + i * (X1 - X0) / n
        make("Rib", lambda bm, x=x: rib(bm, x), Vector((0, 0, 0)), FRAME, r, smooth=False)
    # long purlins tying the ribs together
    for k in (2, 5, 9, 13, 16):
        z, y = arch(math.pi * k / ARCH_N)
        box("Purlin", (X1 - X0, 0.08, 0.08), ((X0 + X1) / 2, y + 0.03, z), FRAME, r)


def step_glass():
    r = ROOT["gh"]

    def shell(bm):
        rows = []
        for x in (X0, X1):
            rows.append([bm.verts.new(P(x, arch(math.pi * k / ARCH_N)[1], arch(math.pi * k / ARCH_N)[0])) for k in range(ARCH_N + 1)])
        for k in range(ARCH_N):
            bm.faces.new((rows[0][k], rows[1][k], rows[1][k + 1], rows[0][k + 1]))

    make("Glass", shell, Vector((0, 0, 0)), GLASS, r)

    def end_wall(bm, x, door):
        pts = []
        if door:
            pts += [(HW, BASE), (A["doorHalf"] + 0.15, BASE), (A["doorHalf"] + 0.15, A["h"] + 0.1),
                    (-A["doorHalf"] - 0.15, A["h"] + 0.1), (-A["doorHalf"] - 0.15, BASE), (-HW, BASE)]
        else:
            pts += [(HW, BASE), (-HW, BASE)]
        pts += [arch(math.pi * k / ARCH_N)[::-1][::-1] for k in range(ARCH_N - 1, 0, -1)]
        vs = [bm.verts.new(P(x, y, z)) for z, y in pts]
        f = bm.faces.new(vs)
        bmesh.ops.triangulate(bm, faces=[f])

    make("Glass", lambda bm: end_wall(bm, X1, True), Vector((0, 0, 0)), GLASS, r)
    # the west end is a steel wall: the machines and tanks stand against it
    make("WestWall", lambda bm: end_wall(bm, X0 - 0.05, False), Vector((0, 0, 0)), WHITE, r)
    for z in (-2.5, 0, 2.5):
        box("WestWallRib", (0.08, arch_y(z) - BASE - 0.1, 0.1), (X0 + 0.02, (arch_y(z) + BASE) / 2, z), FRAME, r)


def step_airlock():
    r = ROOT["gh"]
    x0, x1, hw, h = A["x0"], A["x1"], A["hw"], A["h"]
    xm = (x0 + x1) / 2
    for s in (-1, 1):
        box("AirlockWall", (x1 - x0, h, 0.12), (xm, h / 2, s * hw), WHITE, r, bevel=0.02)
        box("AirlockStripe", (x1 - x0 + 0.02, 0.18, 0.13), (xm, 1.2, s * hw), TEAL, r)
        box("Glass", (0.8, 0.6, 0.14), (xm, 1.7, s * hw), GLASS, r)        # little side windows
    box("AirlockRoof", (x1 - x0 + 0.3, 0.16, 2 * hw + 0.3), (xm, h + 0.08, 0), WHITE, r, bevel=0.03)
    dh, dw = A["doorH"], A["doorHalf"]
    for s in (-1, 1):   # the outer wall either side of the door
        box("AirlockWall", (0.14, h, hw - dw), (x1, h / 2, s * (dw + (hw - dw) / 2)), WHITE, r)
    box("AirlockWall", (0.14, h - dh, 2 * dw), (x1, (h + dh) / 2, 0), WHITE, r)
    for x in (x0 + 0.02, x1 + 0.08):        # yellow-black door frames, both doors
        for s in (-1, 1):
            box("DoorFrame", (0.1, dh, 0.12), (x, dh / 2, s * (dw + 0.06)), YELLOW, r)
        box("DoorFrame", (0.1, 0.12, 2 * dw + 0.24), (x, dh + 0.06, 0), YELLOW, r)
        for k in range(5):
            box("HazardStripe", (0.11, 0.06, 0.13), (x, 0.4 + k * 0.6, -dw - 0.06), DARK, r, rot=(0.6, 0, 0))
    # door tracks (the page slides the doors) and a step
    for x in (x0 + 0.12, x1 - 0.12):
        box("DoorTrack", (0.08, 0.06, 4 * dw + 0.2), (x, dh + 0.18, 0), DARK, r)
    box("Step", (0.6, 0.12, 2 * dw + 0.4), (x1 + 0.4, 0.06, 0), GRATE, r)
    # the sign over the outer door (the page writes his words on it)
    box("SignBoard", (0.06, 0.34, 1.8), (x1 + 0.1, h - 0.1, 0), BOARD, r)
    box("SignEdge", (0.04, 0.4, 1.9), (x1 + 0.07, h - 0.1, 0), TEAL, r)
    # an amber beacon on the roof
    cyl("Beacon", 0.1, 0.18, (xm, h + 0.25, 0), mat("BeaconAmber", "#e0a030", 0.0, 0.4, glow=1.5), r)


def step_beds():
    r = ROOT["gh"]
    for bed in L["beds"]:
        x0, x1, z0, z1, top = bed["x0"], bed["x1"], bed["z0"], bed["z1"], bed["top"]
        xm, zm, w, d = (x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0
        box("BedTrough", (w, 0.3, d), (xm, top - 0.15, zm), BEDMAT, r, bevel=0.02)
        box("BedSoil", (w - 0.1, 0.02, d - 0.1), (xm, top + 0.005, zm), SOIL, r)
        for x in (x0 + 0.15, xm, x1 - 0.15):
            for z in (z0 + 0.1, z1 - 0.1):
                box("BedLeg", (0.06, top - 0.3, 0.06), (x, (top - 0.3) / 2, z), BEDMAT, r)
        box("BedShelf", (w - 0.2, 0.03, d - 0.1), (xm, 0.25, zm), BEDMAT, r)
        # a drip line along the bed, fed from the manifold, with little emitters
        tube("DripLine", [(x0 - 0.2, top + 0.06, zm + (0.45 if zm > 0 else -0.45)), (x1, top + 0.06, zm + (0.45 if zm > 0 else -0.45))], 0.015, HOSE, r)
        if not bed["pots"]:      # seed trays waiting on the other bed
            for i in range(6):
                box("SeedTray", (0.9, 0.06, 0.5), (x0 + 0.7 + i * 1.25, top + 0.04, zm), mat("TrayBlack", "#26292c", 0.0, 0.7), r)
                box("TraySoil", (0.84, 0.02, 0.44), (x0 + 0.7 + i * 1.25, top + 0.075, zm), SOIL, r)
    # the hydroponic channels along the walls: white troughs with holes for future plants
    for ch in L["channels"]:
        xm, w = (ch["x0"] + ch["x1"]) / 2, ch["x1"] - ch["x0"]
        for k, dz in enumerate((-0.18, 0.18)):
            box("Channel", (w, 0.1, 0.16), (xm, ch["y"] + k * 0.0, ch["z"] + dz), PVC, r)
            for i in range(int(w / 0.5)):
                cyl("ChannelHole", 0.045, 0.01, (ch["x0"] + 0.25 + i * 0.5, ch["y"] + 0.052, ch["z"] + dz), DARK, r, segs=6)
        for x in (ch["x0"] + 0.2, xm, ch["x1"] - 0.2):
            box("ChannelStand", (0.05, ch["y"] - 0.05, 0.05), (x, (ch["y"] - 0.05) / 2, ch["z"]), STEEL, r)
            box("ChannelStand", (0.05, 0.05, 0.5), (x, ch["y"] - 0.06, ch["z"]), STEEL, r)
        tube("ChannelReturn", [(ch["x0"] - 0.1, ch["y"], ch["z"]), (ch["x0"] - 0.1, 0.2, ch["z"]), (-0.6, 0.2, ch["z"] * 0.95)], 0.03, PVC, r)


def step_lights_and_duct():
    r = ROOT["gh"]
    for gl in L["growLights"]:
        xm, w = (gl["x0"] + gl["x1"]) / 2, gl["x1"] - gl["x0"]
        box("LightHousing", (w, 0.08, 0.3), (xm, gl["y"] + 0.04, gl["z"]), DARK, r)
        box("GrowLight", (w - 0.1, 0.02, 0.24), (xm, gl["y"] - 0.005, gl["z"]), GROW, r)
        for x in (gl["x0"] + 0.4, xm, gl["x1"] - 0.4):
            top = arch_y(gl["z"]) - 0.05
            cyl("Hanger", 0.008, top - gl["y"], (x, (top + gl["y"]) / 2, gl["z"]), STEEL, r, segs=6)
    # the air duct: up from the air handler, then along the ridge, with diffusers
    d = L["duct"]
    am = L["machines"]["air"]
    tube("Duct", [(am["x"], am["h"], am["z"]), (am["x"], d["y"] - 0.4, am["z"]), (am["x"], d["y"], -0.6), (d["x1"], d["y"], -0.6)], d["r"], FOIL, r, segs=14)
    for x in range(int(am["x"]) + 2, int(d["x1"]), 2):
        cyl("Diffuser", d["r"] * 0.9, 0.12, (x, d["y"] - d["r"] - 0.05, -0.6), DARK, r, segs=14)
    # sensor pods: little boxes with a light, hung through the house (the page's readings come from "these")
    for x, z in ((-4, 0.0), (2.5, 0.0), (6.5, 0.0)):
        box("SensorPod", (0.16, 0.22, 0.12), (x, 2.8, z + 0.6), WHITE, r, bevel=0.01)
        cyl("SensorWire", 0.006, arch_y(z + 0.6) - 2.9, (x, (arch_y(z + 0.6) + 2.9) / 2, z + 0.6), DARK, r, segs=5)


def m_frame(k):
    m = L["machines"][k]
    return m, m["x"], m["z"], m["w"], m["d"], m["h"]


def step_oxygen():
    r = ROOT["gh"]
    m, x, z, w, d, h = m_frame("oxygen")
    fz = z + d / 2
    box("O2Cabinet", (w * 0.55, h, d), (x + w * 0.2, h / 2, z), WHITE, r, bevel=0.03)
    box("O2Band", (w * 0.55 + 0.02, 0.14, d + 0.02), (x + w * 0.2, h - 0.35, z), FILTER, r)
    box("O2Vents", (w * 0.4, 0.5, 0.02), (x + w * 0.2, 0.55, fz + 0.005), DARK, r)
    # the electrolysis stack: a column of plates you can see through a window
    for i in range(9):
        box("StackPlate", (0.5, 0.04, 0.5), (x + w * 0.2, 0.95 + i * 0.07, z), COPPER if i % 2 else DARK, r)
    box("Glass", (0.6, 0.75, 0.02), (x + w * 0.2, 1.22, fz + 0.01), GLASS, r)
    # the bubble column (the page fills it with rising bubbles) and its frame
    b = L["bubbles"]
    bx = x + b["dx"]
    cyl("Glass", b["r"], b["y1"] - b["y0"], (bx, (b["y0"] + b["y1"]) / 2, fz - 0.3), GLASS, r, segs=18)
    for y in (b["y0"] - 0.05, b["y1"] + 0.05):
        cyl("ColumnCap", b["r"] + 0.03, 0.1, (bx, y, fz - 0.3), STEEL, r, segs=18)
    box("ColumnBase", (0.6, 0.3, 0.6), (bx, 0.15, fz - 0.3), DARK, r)
    # pipes: water in, oxygen to the tanks, hydrogen up through the roof
    tube("O2Pipe", [(x + w * 0.45, 1.9, z), (x - w / 2 - 0.4, 1.9, z), (L["o2Tanks"][0][0], 1.9, L["o2Tanks"][0][1])], 0.035, GREEN, r)
    tube("H2Vent", [(x + w * 0.3, h, z - 0.2), (x + w * 0.3, arch_y(z - 0.2) + 0.6, z - 0.2)], 0.04, STEEL, r)
    cyl("H2VentCap", 0.08, 0.06, (x + w * 0.3, arch_y(z - 0.2) + 0.65, z - 0.2), DARK, r)
    # two oxygen storage tanks against the west wall
    for tx, tz in L["o2Tanks"]:
        cyl("O2Tank", 0.34, 2.0, (tx, 1.1, tz), TANKWHITE, r, segs=20)
        ball("O2TankTop", 0.34, (tx, 2.1, tz), TANKWHITE, r, squash=(1, 0.5, 1), segs=16)
        cyl("O2TankCollar", 0.35, 0.15, (tx, 1.8, tz), GREEN, r, segs=20)
        cyl("O2TankFoot", 0.3, 0.1, (tx, 0.05, tz), DARK, r, segs=16)
        cyl("O2Valve", 0.05, 0.15, (tx, 2.35, tz), STEEL, r, segs=8)


def step_water():
    r = ROOT["gh"]
    m, x, z, w, d, h = m_frame("water")
    box("WaterSkid", (w, 0.12, d), (x, 0.06, z), DARK, r)
    hp = L["hopper"]
    # the ice hopper: an upside-down pyramid on legs, over the melter tank
    hw_ = hp["w"] / 2

    def hopper(bm):
        top = [bm.verts.new(P(hp["x"] + sx * hw_, hp["y1"], hp["z"] + sz * hw_)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        bot = [bm.verts.new(P(hp["x"] + sx * 0.12, hp["y0"], hp["z"] + sz * 0.12)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((top[i], top[j], bot[j], bot[i]))
        bm.faces.new(list(reversed(bot)))
    make("IceHopper", hopper, Vector((0, 0, 0)), STEEL, r)
    for sx in (-1, 1):
        for sz in (-1, 1):
            box("HopperLeg", (0.05, hp["y1"] - 0.1, 0.05), (hp["x"] + sx * (hw_ - 0.05), (hp["y1"] - 0.1) / 2, hp["z"] + sz * (hw_ - 0.05)), STEEL, r)
    cyl("MelterTank", 0.33, 0.8, (hp["x"], 0.55, hp["z"]), TANKWHITE, r, segs=18)
    cyl("MelterBand", 0.34, 0.08, (hp["x"], 0.7, hp["z"]), RED, r, segs=18)
    # two filters and the clear tank (the page shows the water level in it)
    for i, fx in enumerate((-4.35, -3.95)):
        cyl("Filter", 0.12, 1.2, (fx, 0.75, z + 0.1), FILTER, r, segs=14)
        cyl("FilterCap", 0.13, 0.08, (fx, 1.38, z + 0.1), DARK, r, segs=14)
    wt = L["waterTank"]
    cyl("Glass", wt["r"], wt["y1"] - wt["y0"], (wt["x"], (wt["y0"] + wt["y1"]) / 2, wt["z"]), GLASS, r, segs=22)
    for y in (wt["y0"] - 0.03, wt["y1"] + 0.03):
        cyl("TankRing", wt["r"] + 0.03, 0.07, (wt["x"], y, wt["z"]), STEEL, r, segs=22)
    for a in (0.7, 2.4, 3.9, 5.5):
        box("TankPost", (0.04, wt["y1"] - wt["y0"], 0.04), (wt["x"] + math.cos(a) * (wt["r"] + 0.03), (wt["y0"] + wt["y1"]) / 2, wt["z"] + math.sin(a) * (wt["r"] + 0.03)), STEEL, r)
    tube("WaterPipe", [(hp["x"] + 0.33, 0.4, hp["z"]), (-4.35, 0.4, z + 0.1)], 0.03, PVC, r)
    tube("WaterPipe", [(-3.95, 1.3, z + 0.1), (-3.95, 1.7, z + 0.1), (wt["x"], 1.7, z + 0.1), (wt["x"], wt["y1"], wt["z"] - 0.1)], 0.03, PVC, r)
    # the condenser that catches the plants' breath, fed from the air handler
    box("Condenser", (0.5, 0.6, 0.5), (-2.75, 2.0, z - 0.1), STEEL, r, bevel=0.02)
    tube("CondensatePipe", [(-2.75, 1.7, z - 0.1), (-2.75, 0.3, z - 0.1), (wt["x"], 0.3, wt["z"])], 0.025, PVC, r)


def step_air():
    r = ROOT["gh"]
    m, x, z, w, d, h = m_frame("air")
    fz = z + d / 2
    box("AirCabinet", (w, h, d), (x, h / 2, z), mat("AirGrey", "#7c8389", 0.4, 0.5), r, bevel=0.03)
    box("AirStripe", (w + 0.02, 0.12, d + 0.02), (x, h - 0.2, z), YELLOW, r)
    f = L["fan"]
    ring("FanShroud", f["r"] + 0.04, 0.05, (x, f["y"], fz + 0.03), DARK, r, axis="z", segs=24)
    cyl("FanHole", f["r"], 0.03, (x, f["y"], fz), mat("FanHole", "#15181b", 0.0, 0.9), r, axis="z", segs=24)
    for i in range(5):     # guard wires in front of the fan
        box("FanGuard", (2 * f["r"], 0.015, 0.015), (x, f["y"] - f["r"] + 0.2 + i * 0.18, fz + 0.12), STEEL, r)
    # the dust filter box on its side, and the CO2 intake pipe from the mast outside
    box("FilterBox", (0.45, 0.8, 0.8), (x - w / 2 - 0.25, 0.9, z), FILTER, r, bevel=0.02)
    mt = L["mast"]
    tube("IntakePipe", [(x - w / 2 - 0.25, 1.3, z), (x - w / 2 - 0.25, 2.2, z), (mt["x"], 2.2, mt["z"]),
                        (mt["x"], 4.6, mt["z"])], 0.06, STEEL, r)
    ball("IntakeFilter", 0.22, (mt["x"], 4.8, mt["z"]), WHITE, r, squash=(1, 0.8, 1), segs=14)
    cyl("IntakeCap", 0.28, 0.05, (mt["x"], 5.0, mt["z"]), DARK, r, segs=14)
    box("Compressor", (0.6, 0.45, 0.5), (x + 0.55, 0.3, z - 0.1), BLUE, r, bevel=0.02)


def step_south_machines():
    r = ROOT["gh"]
    # battery bank: a rack of cell modules (the page shows the charge bar)
    m, x, z, w, d, h = m_frame("solar")
    box("BatteryRack", (w, h, d), (x, h / 2, z), DARK, r, bevel=0.02)
    for row in range(3):
        for col in range(3):
            box("Cell", (0.42, 0.3, 0.06), (x - 0.47 + col * 0.47, 0.35 + row * 0.42, z - d / 2 - 0.01), BLUE, r, bevel=0.01)
    tube("PowerCable", [(x + w / 2, 0.3, z), (x + w / 2 + 0.3, 0.3, z), (x + w / 2 + 0.3, 0.12, HW - 0.3)], 0.04, HOSE, r)
    # heater: a cabinet with a grille window (the page makes the coils glow)
    m, x, z, w, d, h = m_frame("heater")
    box("HeaterCabinet", (w, h, d), (x, h / 2, z), mat("HeaterBody", "#585e64", 0.4, 0.5), r, bevel=0.03)
    box("HeaterBand", (w + 0.02, 0.1, d + 0.02), (x, h - 0.15, z), RED, r)
    for i in range(6):
        box("HeaterGrille", (1.04, 0.02, 0.02), (x, 0.42 + i * 0.13, z - d / 2 - 0.03), DARK, r)
    tube("HeatPipe", [(x, h, z), (x, 2.4, z), (x + 3.4, 2.4, z), (x + 3.4, 2.4, 2.9)], 0.05, COPPER, r)
    # nutrient doser and drip irrigation pump
    m, x, z, w, d, h = m_frame("irrigation")
    box("DoserBench", (w, 0.08, d), (x, 0.9, z), STEEL, r)
    for xx in (x - w / 2 + 0.1, x + w / 2 - 0.1):
        box("DoserLeg", (0.06, 0.9, d - 0.1), (xx, 0.45, z), STEEL, r)
    box("DoserBack", (w, 0.9, 0.06), (x, 1.35, z + d / 2 - 0.03), WHITE, r)
    for t in L["nutrientTanks"]:
        cyl("DosePump", 0.06, 0.12, (t["x"], 1.83, L["nutrientTank"]["z"]), DARK, r, segs=10)
        tube("DoseLine", [(t["x"], 1.83, L["nutrientTank"]["z"]), (t["x"], 1.83, z + 0.25), (-0.95, 1.83, z + 0.25), (-0.95, 0.5, z + 0.25)], 0.012, HOSE, r)
    cyl("PressureVessel", 0.25, 0.8, (-1.05, 0.45, z - 0.05), BLUE, r, segs=16)
    ball("PressureVesselTop", 0.25, (-1.05, 0.85, z - 0.05), BLUE, r, squash=(1, 0.5, 1), segs=14)
    box("Pump", (0.45, 0.3, 0.3), (-1.5, 0.2, z - 0.1), BLUE, r, bevel=0.02)
    cyl("PumpMotor", 0.13, 0.35, (-1.85, 0.2, z - 0.1), DARK, r, axis="x", segs=12)
    # the manifold: from the pump to the drip lines on both beds
    beds = L["beds"]
    tube("Manifold", [(-1.05, 0.15, z - 0.3), (0.3, 0.15, z - 0.3), (0.3, 0.15, -1.75), (0.3, 0.9, -1.75), (beds[1]["x0"] - 0.2, 0.9, -1.75 - 0.45 + 0.45)], 0.03, PVC, r)
    tube("Manifold", [(0.3, 0.15, 1.75 + 0.45), (0.3, 0.9, 1.75 + 0.45), (beds[0]["x0"] - 0.2, 0.9, 1.75 + 0.45)], 0.03, PVC, r)
    # the grow-light driver box
    m, x, z, w, d, h = m_frame("lights")
    box("LightDriver", (w, 0.6, d), (x, h - 0.3, z), DARK, r, bevel=0.02)
    box("LightDriverPost", (0.08, h - 0.6, 0.08), (x, (h - 0.6) / 2, z), STEEL, r)
    tube("LightCable", [(x, h, z), (x, 2.6, z), (L["growLights"][0]["x0"], 2.75, 1.75)], 0.02, HOSE, r)
    # pressure control box by the inner door
    m, x, z, w, d, h = m_frame("hull")
    box("PressureBox", (w, 0.7, d), (x, h - 0.35, z), WHITE, r, bevel=0.02)
    box("PressureBoxPost", (0.08, h - 0.7, 0.08), (x, (h - 0.7) / 2, z), STEEL, r)


def step_console():
    r = ROOT["gh"]
    p = L["panel"]
    x, z, w, d, h = p["x"], p["z"], p["w"], p["d"], p["h"]
    box("ConsoleBase", (w, h, d), (x, h / 2, z), mat("ConsoleGrey", "#4b5157", 0.3, 0.55), r, bevel=0.03)
    box("ConsoleTop", (w + 0.1, 0.06, d + 0.1), (x + 0.05, h + 0.12, z), DARK, r, rot=(0, 0, -0.35))
    for i in range(8):     # a row of chunky buttons
        cyl("Button", 0.035, 0.04, (x + 0.15, h + 0.2, z - 0.9 + i * 0.26),
            [GREEN, YELLOW, RED, FILTER][i % 4], r, segs=10, rot=(0, 0, -0.35))
    sx, sy, sz, sw, sh = p["screen"]
    box("ScreenBezel", (0.08, sh + 0.16, sw + 0.16), (sx - 0.05, sy, sz), SCREEN, r)
    box("ScreenArm", (0.1, sy - sh / 2 - h, 0.1), (sx - 0.05, (sy - sh / 2 + h) / 2, sz), STEEL, r)


def step_outside():
    r = ROOT["gh"]
    sa = L["solarArray"]
    rows = sa["rows"]
    depth = (sa["z1"] - sa["z0"]) / rows
    for i in range(rows):
        zc = sa["z0"] + depth * (i + 0.5)
        w = sa["x1"] - sa["x0"]
        y = 1.0
        box("SolarPanel", (w, 0.05, depth * 0.9), ((sa["x0"] + sa["x1"]) / 2, y, zc), CELLS, r, rot=(-sa["tilt"], 0, 0))
        for k in range(1, int(w / 1.0)):
            box("CellLine", (0.02, 0.055, depth * 0.88), (sa["x0"] + k, y + 0.003, zc), CELL_LINES, r, rot=(-sa["tilt"], 0, 0))
        box("PanelFrame", (w + 0.05, 0.07, 0.05), ((sa["x0"] + sa["x1"]) / 2, y - math.sin(sa["tilt"]) * depth * 0.45, zc + math.cos(sa["tilt"]) * depth * 0.45), STEEL, r)
        for x in (sa["x0"] + 0.3, (sa["x0"] + sa["x1"]) / 2, sa["x1"] - 0.3):
            box("PanelLeg", (0.08, 1.2, 0.08), (x, 0.55, zc - 0.4), STEEL, r)
            box("PanelLeg", (0.08, 0.7, 0.08), (x, 0.35, zc + 0.4), STEEL, r)
    # cable trench from the array to the hull
    box("CableTrench", (0.3, 0.12, abs(sa["z1"]) - HW), (sa["x1"] - 0.5, 0.06, (sa["z1"] - HW) / 2), DARK, r)
    # the ice drill: a little orange derrick, a motor, and a sledge of ice blocks
    dr = L["drill"]
    for a in (0, 2.1, 4.2):
        box("DerrickLeg", (0.1, 3.3, 0.1), (dr["x"] + math.cos(a) * 0.55, 1.55, dr["z"] + math.sin(a) * 0.55), ORANGE, r,
            rot=(math.sin(a) * 0.17, 0, -math.cos(a) * 0.17))
    box("DrillHead", (0.5, 0.5, 0.5), (dr["x"], 3.05, dr["z"]), YELLOW, r, bevel=0.03)
    cyl("DrillPipe", 0.07, 2.8, (dr["x"], 1.4, dr["z"]), STEEL, r, segs=10)
    box("DrillMotor", (0.8, 0.6, 0.6), (dr["x"] + 1.1, 0.3, dr["z"] + 0.3), ORANGE, r, bevel=0.04)
    box("Sledge", (1.2, 0.1, 0.7), (dr["x"] - 1.4, 0.15, dr["z"] + 0.6), STEEL, r)
    for i in range(4):
        box("IceBlock", (0.35, 0.3, 0.3), (dr["x"] - 1.8 + (i % 2) * 0.45 + (i // 2) * 0.2, 0.36 + (i // 2) * 0.3, dr["z"] + 0.6 + (i % 2) * 0.05),
            ICE, r, bevel=0.04)
    ring("SledgeRope", 0.25, 0.02, (dr["x"] - 0.7, 0.2, dr["z"] + 0.6), mat("Rope", "#c9a46a", 0.0, 0.9), r, axis="y")
    # sand drifted against the bags
    ball("Drift", 0.9, (X0 - 0.4, 0.0, 2.0), SAND, r, squash=(0.6, 0.35, 2.2), segs=10)
    ball("Drift", 0.8, (3.0, 0.0, -HW - 0.4), SAND, r, squash=(2.4, 0.3, 0.6), segs=10)


STEPS = [("floor, walkway and regolith-bag base wall", step_floor), ("steel ribs", step_ribs), ("glass hull", step_glass),
         ("airlock", step_airlock), ("grow beds and hydroponic channels", step_beds),
         ("grow lights, air duct and sensors", step_lights_and_duct), ("oxygen maker and storage tanks", step_oxygen),
         ("water recovery", step_water), ("air handler and CO2 intake", step_air),
         ("battery bank, heater, nutrient doser, pump", step_south_machines), ("control console", step_console),
         ("solar array, ice drill and sledge", step_outside)]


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
    cam.location = (19, -16, 11)
    cam.rotation_euler = (Vector((0, 0, 1.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 30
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
    r3d.view_distance = 32.0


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

