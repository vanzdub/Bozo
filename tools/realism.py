"""Near-realistic surfaces for Bozo's world, made in Blender from procedural nodes (no photos).

Two uses, one set of recipes:

1. In the .blend (tools/world_model.py calls dress()): every shared material gets a real
   surface: painted steel with scuffs and grime, corrugated walls with rust streaks, Mars
   regolith with ripples and pebbles, concrete with stains and seams, rough rock, wood grain.
   Coordinates are the object's own (metres), so it looks right at any size in Cycles or Eevee.

2. For the web page (run this file on its own): the same recipes are baked to small seamless
   textures (colour, normal, roughness) in web/textures/, which world.js puts on the ground,
   warehouse, rocks and, as a fine grime layer, on every model.

    /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
        --python tools/realism.py -- web/textures

Seamless tiling: in bake mode each noise is sampled on a 4D torus ((cos u, sin u, cos v), w = sin v),
so the left edge meets the right and the top meets the bottom with no seam.
"""
import math
import os
import sys

import bpy

TAU = 2 * math.pi


def lin(hexcol):
    c = tuple(int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c) + (1.0,)


# ------------------------------------------------------------------ a tiny node-graph helper
class G:
    """Build a shader graph in a few lines. mode 'tile' = seamless 0..1 UV square (for baking),
    mode 'object' = the object's own coordinates in metres (for the .blend)."""

    def __init__(self, tree, mode="object", size=4.0):
        self.t, self.mode, self.size = tree, mode, size
        self.x = -1400
        tc = self.node("ShaderNodeTexCoord")
        if mode == "tile":
            sep = self.node("ShaderNodeSeparateXYZ")
            self.link(tc.outputs["UV"], sep.inputs[0])
            self.u, self.v = sep.outputs[0], sep.outputs[1]
        else:
            self.co = tc.outputs["Object"]
            sep = self.node("ShaderNodeSeparateXYZ")
            self.link(self.co, sep.inputs[0])
            self.u, self.v, self.w = sep.outputs[0], sep.outputs[1], sep.outputs[2]

    def node(self, kind, **props):
        n = self.t.nodes.new(kind)
        n.location = (self.x, 0)
        self.x += 30
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.t.links.new(a, b)

    def val(self, x):
        if isinstance(x, (int, float)):
            n = self.node("ShaderNodeValue")
            n.outputs[0].default_value = x
            return n.outputs[0]
        return x

    def math(self, op, a, b=None, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                self.link(x, n.inputs[i])
        return n.outputs[0]

    def vec(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        for i, s in enumerate((x, y, z)):
            if isinstance(s, (int, float)):
                n.inputs[i].default_value = s
            else:
                self.link(s, n.inputs[i])
        return n.outputs[0]

    def coords(self, fu, fv):
        """Coordinates for a noise of fu x fv features across the tile (or per metre-ish in object mode).
        Returns (vector, w) for a 4D noise."""
        if self.mode == "tile":
            a = self.math("MULTIPLY", self.u, TAU)
            b = self.math("MULTIPLY", self.v, TAU)
            ru, rv = fu / TAU, fv / TAU
            x = self.math("MULTIPLY", self.math("COSINE", a), ru)
            y = self.math("MULTIPLY", self.math("SINE", a), ru)
            z = self.math("MULTIPLY", self.math("COSINE", b), rv)
            w = self.math("MULTIPLY", self.math("SINE", b), rv)
            return self.vec(x, y, z), w
        k = 1.0 / self.size
        x = self.math("MULTIPLY", self.u, fu * k)
        y = self.math("MULTIPLY", self.v, fv * k)
        z = self.math("MULTIPLY", self.w, max(fu, fv) * k)
        return self.vec(x, y, z), self.val(0.0)

    def noise(self, fu, fv=None, detail=4.0, rough=0.55, distort=0.0, seed=0.0):
        vec, w = self.coords(fu, fv or fu)
        n = self.node("ShaderNodeTexNoise", noise_dimensions="4D")
        n.inputs["Scale"].default_value = 1.0
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distort
        self.link(vec, n.inputs["Vector"])
        self.link(self.math("ADD", w, seed * 7.31), n.inputs["W"])
        return n.outputs["Fac"]

    def voronoi(self, fu, fv=None, feature="F1", out="Distance", seed=0.0):
        vec, w = self.coords(fu, fv or fu)
        n = self.node("ShaderNodeTexVoronoi", voronoi_dimensions="4D", feature=feature)
        n.inputs["Scale"].default_value = 1.0
        self.link(vec, n.inputs["Vector"])
        self.link(self.math("ADD", w, seed * 3.17), n.inputs["W"])
        return n.outputs[out]

    def ramp(self, x, lo, hi, a=0.0, b=1.0):
        n = self.node("ShaderNodeMapRange", clamp=True)
        n.inputs["From Min"].default_value = lo
        n.inputs["From Max"].default_value = hi
        n.inputs["To Min"].default_value = a
        n.inputs["To Max"].default_value = b
        self.link(x, n.inputs["Value"])
        return n.outputs["Result"]

    def mix(self, fac, a, b):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type="MIX", clamp_factor=True)
        self.link(self.val(fac), n.inputs[0])
        for i, c in ((6, a), (7, b)):
            if isinstance(c, tuple):
                n.inputs[i].default_value = c
            else:
                self.link(c, n.inputs[i])
        return n.outputs[2]

    def multiply(self, a, b):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        n.inputs[0].default_value = 1.0
        for i, c in ((6, a), (7, b)):
            if isinstance(c, tuple):
                n.inputs[i].default_value = c
            else:
                self.link(c, n.inputs[i])
        return n.outputs[2]

    def gray(self, x):
        """A value as a colour (for multiplying)."""
        n = self.node("ShaderNodeCombineColor")
        for i in range(3):
            self.link(x, n.inputs[i])
        return n.outputs[0]

    def stripes(self, along, count):
        """0..1 sine stripes, `count` per tile (u or v), seamless."""
        coord = self.u if along == "u" else self.v
        if self.mode != "tile":
            count = count / self.size
        s = self.math("SINE", self.math("MULTIPLY", coord, TAU * count))
        return self.math("ADD", self.math("MULTIPLY", s, 0.5), 0.5)

    def bump(self, height, strength=0.5, dist=0.02, normal=None):
        n = self.node("ShaderNodeBump")
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = dist
        self.link(height, n.inputs["Height"])
        if normal is not None:
            self.link(normal, n.inputs["Normal"])
        return n.outputs["Normal"]


# ------------------------------------------------------------------ the recipes
# Each returns (base colour socket, roughness socket, normal socket, metallic float).
def r_regolith(g, base="#b4592f"):
    big = g.noise(3, detail=3, rough=0.5)
    mid = g.noise(14, detail=6, rough=0.6, seed=1)
    c1, c2, c3 = lin(base), lin("#8f4122"), lin("#c9764a")
    col = g.mix(g.ramp(big, 0.35, 0.65), c2, c1)
    col = g.mix(g.ramp(mid, 0.55, 0.75, 0, 0.45), col, c3)
    peb = g.voronoi(45, seed=2)
    pebbles = g.math("MULTIPLY", g.ramp(peb, 0.0, 0.3, 1, 0), g.ramp(g.noise(6, seed=5), 0.4, 0.6))
    col = g.mix(g.math("MULTIPLY", pebbles, 0.55), col, lin("#5a2a18"))
    fine = g.noise(90, detail=8, rough=0.7, seed=3)
    col = g.multiply(col, g.gray(g.ramp(fine, 0.3, 0.7, 0.86, 1.04)))
    warp = g.noise(4, detail=2, seed=4)
    rip = g.stripes("v", 9)
    rip = g.math("SINE", g.math("ADD", g.math("MULTIPLY", g.v, TAU * 9), g.math("MULTIPLY", warp, 6.0)))
    rip = g.math("MULTIPLY", g.math("ADD", rip, 1.0), 0.5)
    h = g.math("ADD", g.math("MULTIPLY", rip, 0.45), g.math("ADD", g.math("MULTIPLY", mid, 0.4), g.math("MULTIPLY", pebbles, 0.7)))
    h = g.math("ADD", h, g.math("MULTIPLY", fine, 0.12))
    rough = g.ramp(fine, 0.3, 0.7, 0.86, 0.97)
    return col, rough, g.bump(h, 0.5, 0.03), 0.0


def r_rock(g, base="#7d3c22"):
    n1 = g.noise(5, detail=8, rough=0.65, distort=0.3)
    cr = g.voronoi(4, feature="DISTANCE_TO_EDGE", seed=1)
    cracks = g.math("MULTIPLY", g.ramp(cr, 0.0, 0.03, 1, 0), g.ramp(g.noise(5, seed=6), 0.5, 0.62))
    n1 = g.math("ADD", n1, g.math("MULTIPLY", g.noise(18, detail=8, seed=7), 0.25))
    col = g.mix(g.ramp(n1, 0.35, 0.7), lin("#4c2516"), lin(base))
    col = g.mix(g.ramp(g.noise(20, detail=6, seed=2), 0.6, 0.8, 0, 0.5), col, lin("#b06a44"))   # dust on top
    col = g.mix(g.math("MULTIPLY", cracks, 0.7), col, lin("#24120b"))
    h = g.math("SUBTRACT", n1, g.math("MULTIPLY", cracks, 0.4))
    return col, g.ramp(n1, 0.3, 0.7, 0.75, 0.95), g.bump(h, 0.8, 0.05), 0.0


def r_corrugated(g, base="#8a8f93", ribs=10, rust=0.35):
    rib = g.stripes("u", ribs)
    streak = g.noise(28, 2, detail=4, rough=0.6)        # long vertical streaks
    blot = g.noise(3, detail=5, rough=0.6, seed=1)
    paint = g.mix(g.ramp(streak, 0.3, 0.7, 0, 0.35), lin(base), lin("#5c6266"))
    rustm = g.ramp(g.math("ADD", g.math("MULTIPLY", blot, 0.7), g.math("MULTIPLY", streak, 0.4)), 0.7 - rust * 0.2, 0.85 - rust * 0.15)
    rustc = g.mix(g.ramp(g.noise(30, detail=6, seed=2), 0.3, 0.7), lin("#6b2f16"), lin("#a4521f"))
    col = g.mix(rustm, paint, rustc)
    dirt = g.ramp(g.v, 0.0, 0.25, 0.65, 1.0) if g.mode == "tile" else g.val(1.0)   # grime near the bottom of a tile
    col = g.multiply(col, g.gray(g.math("ADD", g.math("MULTIPLY", g.math("SUBTRACT", 1.0, rib), 0.12), g.math("MULTIPLY", dirt, 0.85))))
    fine = g.noise(80, detail=6, seed=3)
    h = g.math("ADD", rib, g.math("MULTIPLY", fine, 0.08))
    rough = g.math("ADD", g.ramp(fine, 0.3, 0.7, 0.42, 0.6), g.math("MULTIPLY", rustm, 0.35))
    return col, rough, g.bump(h, 0.6, 0.04), 0.35


def r_concrete(g, base="#7b7d7c"):
    n1 = g.noise(4, detail=6, rough=0.6)
    stain = g.noise(2, detail=3, seed=1)
    col = g.mix(g.ramp(n1, 0.35, 0.65), lin("#5f615f"), lin("#8c8e8a"))
    col = g.mix(g.ramp(stain, 0.62, 0.8, 0, 0.6), col, lin("#4b4840"))   # oil stains
    pores = g.voronoi(110, seed=2)
    pore = g.ramp(pores, 0.0, 0.2, 1, 0)
    col = g.multiply(col, g.gray(g.ramp(pore, 0, 1, 1.0, 0.7)))
    col = g.multiply(col, g.gray(g.ramp(g.noise(40, detail=6, seed=5), 0.3, 0.7, 0.88, 1.06)))
    # saw-cut seams on the tile edge (one slab per tile)
    if g.mode == "tile":
        eu = g.math("MINIMUM", g.u, g.math("SUBTRACT", 1.0, g.u))
        ev = g.math("MINIMUM", g.v, g.math("SUBTRACT", 1.0, g.v))
        seam = g.ramp(g.math("MINIMUM", eu, ev), 0.0, 0.004, 1, 0)
    else:
        seam = g.val(0.0)
    col = g.mix(g.math("MULTIPLY", seam, 0.8), col, lin("#3a3a38"))
    cr = g.voronoi(3, feature="DISTANCE_TO_EDGE", seed=3)
    crack = g.math("MULTIPLY", g.ramp(cr, 0.0, 0.006, 1, 0), g.ramp(g.noise(5, seed=4), 0.55, 0.7))
    col = g.mix(crack, col, lin("#2e2e2c"))
    h = g.math("SUBTRACT", g.math("MULTIPLY", n1, 0.3), g.math("ADD", g.math("MULTIPLY", pore, 0.3), g.math("ADD", seam, crack)))
    rough = g.ramp(stain, 0.6, 0.8, 0.88, 0.55)
    return col, rough, g.bump(h, 0.6, 0.02), 0.0


def r_grime(g):
    """A near-white detail layer for everything else: grime in the low spots, scuffs, fine dents.
    The page multiplies each model's own colour by it, so colours stay as they were designed."""
    n1 = g.noise(3, detail=5, rough=0.6)
    n2 = g.noise(16, detail=6, rough=0.65, seed=1)
    scratch = g.noise(90, 6, detail=2, seed=2)                 # fine horizontal brushed scratches
    dents = g.voronoi(10, seed=3)
    dent = g.ramp(dents, 0.0, 0.35, 1, 0)
    v = g.math("ADD", g.ramp(n1, 0.45, 0.75, 1.0, 0.72), g.math("MULTIPLY", g.ramp(n2, 0.55, 0.8, 0, 1), -0.12))
    col = g.mix(0.0, g.gray(v), lin("#ffffff"))
    col = g.multiply(col, g.gray(g.ramp(scratch, 0.62, 0.68, 1.0, 1.08)))
    h = g.math("ADD", g.math("MULTIPLY", dent, -0.25), g.math("ADD", g.math("MULTIPLY", scratch, 0.15), g.math("MULTIPLY", n2, 0.25)))
    rough = g.math("ADD", g.ramp(n1, 0.4, 0.75, 0.45, 0.85), g.math("MULTIPLY", g.ramp(scratch, 0.62, 0.68, 0, 1), -0.15))
    return col, rough, g.bump(h, 0.6, 0.03), 0.0


def r_painted(g, base, metal=0.25, rough=0.55, grime=True):
    gc, gr, gn, _ = r_grime(g)
    col = g.multiply(lin(base), gc)
    edge = g.noise(6, detail=4, seed=5)
    chip = g.ramp(edge, 0.72, 0.76)
    col = g.mix(g.math("MULTIPLY", chip, 0.85), col, lin("#5b4a3e"))    # paint chipped to bare metal
    r = g.math("ADD", g.math("MULTIPLY", gr, 0.5), rough * 0.5)
    return col, r, gn, metal


def r_wood(g, base="#8a5a33"):
    grain = g.noise(3, 40, detail=6, rough=0.6, distort=1.5)
    rings = g.math("FRACT", g.math("MULTIPLY", grain, 9.0))
    col = g.mix(g.ramp(rings, 0.2, 0.8), lin(base), lin("#5e3a1f"))
    col = g.multiply(col, g.gray(g.ramp(g.noise(8, seed=1), 0.3, 0.7, 0.85, 1.05)))
    return col, g.ramp(rings, 0, 1, 0.6, 0.78), g.bump(rings, 0.15, 0.01), 0.0


def r_rust(g, base="#8f3f1c"):
    n1 = g.noise(6, detail=8, rough=0.7, distort=0.5)
    flake = g.voronoi(40, seed=1)
    col = g.mix(g.ramp(n1, 0.3, 0.7), lin("#5a230e"), lin(base))
    col = g.mix(g.ramp(flake, 0.0, 0.2, 0.5, 0), col, lin("#c06a2c"))
    return col, g.ramp(n1, 0.3, 0.7, 0.8, 0.98), g.bump(g.math("ADD", n1, flake), 0.6, 0.03), 0.15


# ------------------------------------------------------------------ dressing the .blend
SKIP = ("glow", "glass", "screen", "jar", "window", "light", "bulb", "eye", "visor", "sun disc", "earth",
        "skylight", "frost", "paper", "porthole", "sign", "ink", "menu", "text", "chest", "beacon", "seedling")


def kind_for(name):
    n = name.lower()
    if any(k in n for k in SKIP):
        return None
    if "sand" in n or "regolith" in n or n.endswith("soil") or "slab" in n and "sand" in n:
        return "regolith"
    if "rock" in n:
        return "rock"
    if "warehouse wall" in n or "warehouse rib" in n:
        return "corrugated"
    if "warehouse roof" in n:
        return "roof"
    if "concrete" in n or "slab" in n or "blocks" in n:
        return "concrete"
    if "wood" in n or "deck" in n or "crate wood" in n or "cork" in n or "table" == n.split()[-1]:
        return "wood"
    if n.split()[-1] in ("rust", "rustpatch") or "rust" in n and "sign" not in n:
        return "rust"
    return "painted"


def dress(materials):
    """Swap each plain material's Principled inputs for a near-realistic procedural surface.
    The material keeps its name and colour, so editing stays the same; glowing, glass and
    printed bits are left as they are."""
    done = 0
    for m in materials:
        if not m.use_nodes or m.get("realism"):
            continue
        kind = kind_for(m.name)
        if kind is None:
            continue
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if bsdf is None or bsdf.inputs["Emission Strength"].default_value > 0 or bsdf.inputs["Alpha"].default_value < 1:
            continue
        c = bsdf.inputs["Base Color"].default_value
        base = "#%02x%02x%02x" % tuple(int(round(255 * (v * 12.92 if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055))) for v in c[:3])
        metal0, rough0 = bsdf.inputs["Metallic"].default_value, bsdf.inputs["Roughness"].default_value
        g = G(m.node_tree, "object", size=1.0)
        if kind == "regolith":
            col, rough, nrm, metal = r_regolith(G(m.node_tree, "object", size=6.0), base)
        elif kind == "rock":
            col, rough, nrm, metal = r_rock(G(m.node_tree, "object", size=2.0), base)
        elif kind == "corrugated":
            col, rough, nrm, metal = r_corrugated(G(m.node_tree, "object", size=4.0), base)
        elif kind == "roof":
            col, rough, nrm, metal = r_corrugated(G(m.node_tree, "object", size=4.0), base, ribs=12, rust=0.8)
        elif kind == "concrete":
            col, rough, nrm, metal = r_concrete(G(m.node_tree, "object", size=4.0), base)
        elif kind == "wood":
            col, rough, nrm, metal = r_wood(g, base)
        elif kind == "rust":
            col, rough, nrm, metal = r_rust(g, base)
        else:
            col, rough, nrm, metal = r_painted(g, base, metal=max(metal0, 0.0), rough=rough0)
        tl = m.node_tree.links
        tl.new(col, bsdf.inputs["Base Color"])
        tl.new(rough, bsdf.inputs["Roughness"])
        tl.new(nrm, bsdf.inputs["Normal"])
        bsdf.inputs["Metallic"].default_value = metal if kind != "painted" else metal0
        m["realism"] = kind
        done += 1
    return done


# ------------------------------------------------------------------ baking seamless textures for the page
# name: (recipe, size in px, metres one tile covers in the page)
BAKES = {
    "regolith": (lambda g: r_regolith(g), 1024, 8.0),
    "rock": (lambda g: r_rock(g), 512, 2.0),
    "wall": (lambda g: r_corrugated(g, ribs=10, rust=0.35), 512, 4.0),
    "roof": (lambda g: r_corrugated(g, base="#4c5054", ribs=12, rust=0.8), 512, 4.0),
    "concrete": (lambda g: r_concrete(g), 512, 4.0),
    "grime": (lambda g: r_grime(g), 512, 1.5),
}


def bake_all(folder, only=None, quality=82):
    os.makedirs(folder, exist_ok=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 4
    sc.render.bake.margin = 0
    bpy.ops.mesh.primitive_plane_add(size=1.0)
    plane = bpy.context.active_object
    written = []
    for name, (recipe, px, _) in BAKES.items():
        if only and name not in only:
            continue
        m = bpy.data.materials.new("bake_" + name)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        out = nt.nodes.get("Material Output")
        col, rough, nrm, metal = recipe(G(nt, "tile"))
        nt.links.new(col, bsdf.inputs["Base Color"])
        nt.links.new(rough, bsdf.inputs["Roughness"])
        nt.links.new(nrm, bsdf.inputs["Normal"])
        bsdf.inputs["Metallic"].default_value = 0.0
        emit = nt.nodes.new("ShaderNodeEmission")
        plane.data.materials.clear()
        plane.data.materials.append(m)
        for chan in ("color", "rough", "normal"):
            img = bpy.data.images.new("%s_%s" % (name, chan), px, px, float_buffer=False)
            img.colorspace_settings.name = "sRGB" if chan == "color" else "Non-Color"
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = img
            nt.nodes.active = tex
            if chan == "normal":
                nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
                bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")
            else:
                nt.links.new(col if chan == "color" else rough, emit.inputs["Color"])
                nt.links.new(emit.outputs[0], out.inputs["Surface"])
                bpy.ops.object.bake(type="EMIT")
            path = os.path.abspath(os.path.join(folder, "%s_%s.webp" % (name, chan)))
            img.filepath_raw = path
            img.file_format = "WEBP"
            sc.render.image_settings.quality = quality
            img.save(filepath=path, quality=quality)
            written.append(path)
            nt.nodes.remove(tex)
            print("baked %s (%d px, %d KB)" % (os.path.basename(path), px, os.path.getsize(path) // 1024))
    return written


if __name__ == "__main__" and "--" in sys.argv:
    args = sys.argv[sys.argv.index("--") + 1:]
    folder = next((a for a in args if not a.startswith("--")), "web/textures")
    only = args[args.index("--only") + 1].split(",") if "--only" in args else None
    bake_all(folder, only)
