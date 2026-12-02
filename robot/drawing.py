"""Bozo's drawings: a small JSON "spec" per memory, rendered by web/draw.js.

Deterministic: the same memory always gives the same picture (seeded by its
id and text). Built from text facts only; nothing is copied from the web.
Real people are never drawn as likenesses: a person becomes a crude symbolic
stick figure plus the things associated with them (instruments, stage, colours).
"""
import hashlib
import math
import random

from .textutil import content_words, stem

# word -> shape name understood by draw.js
SHAPES = {
    "sun": "sun", "star": "star", "moon": "moon", "planet": "planet", "mars": "planet",
    "earth": "planet", "galaxy": "spiral", "comet": "star", "rocket": "rocket", "space": "star",
    "tree": "tree", "forest": "tree", "plant": "flower", "flower": "flower", "rose": "flower",
    "grass": "grass", "fruit": "fruit", "apple": "fruit", "banana": "fruit", "berry": "fruit",
    "dog": "animal", "cat": "animal", "horse": "animal", "cow": "animal", "lion": "animal",
    "tiger": "animal", "bear": "animal", "elephant": "animal", "mammal": "animal", "animal": "animal",
    "wolf": "animal", "fox": "animal", "pig": "animal", "sheep": "animal", "mouse": "animal",
    "bird": "bird", "eagle": "bird", "owl": "bird", "penguin": "bird", "duck": "bird", "chicken": "bird",
    "fish": "fish", "shark": "fish", "whale": "fish", "dolphin": "fish",
    "ocean": "wave", "sea": "wave", "river": "wave", "lake": "wave", "water": "wave", "wave": "wave",
    "rain": "rain", "cloud": "cloud", "weather": "cloud", "storm": "bolt", "snow": "snow",
    "mountain": "mountain", "volcano": "mountain", "hill": "mountain", "desert": "dune",
    "city": "house", "town": "house", "house": "house", "home": "house", "building": "house",
    "capital": "tower", "tower": "tower", "castle": "tower", "church": "tower", "bridge": "bridge",
    "country": "flag", "nation": "flag", "flag": "flag", "king": "crown", "queen": "crown",
    "music": "note", "song": "note", "singer": "note", "band": "note", "album": "note",
    "guitar": "guitar", "piano": "piano", "drum": "drum", "violin": "guitar", "instrument": "note",
    "book": "book", "writer": "book", "novel": "book", "poem": "book", "word": "book", "language": "book",
    "car": "car", "vehicle": "car", "train": "car", "bicycle": "car", "ship": "boat", "boat": "boat",
    "airplane": "rocket", "robot": "robot", "computer": "screen", "machine": "gear", "engine": "gear",
    "tool": "gear", "electricity": "bolt", "energy": "bolt", "light": "sun", "fire": "flame",
    "heat": "flame", "food": "bowl", "bread": "bowl", "cheese": "bowl", "pizza": "bowl", "eat": "bowl",
    "heart": "heart", "love": "heart", "family": "heart", "friend": "heart", "ball": "ball",
    "sport": "ball", "football": "ball", "soccer": "ball", "game": "ball", "art": "brush",
    "painter": "brush", "painting": "brush", "film": "screen", "movie": "screen",
    "person": "person", "man": "person", "woman": "person", "people": "person", "human": "person",
    "child": "person", "scientist": "person", "physicist": "person", "president": "person",
    "atom": "atom", "physics": "atom", "chemistry": "atom", "number": "digits", "math": "digits",
    "time": "clock", "clock": "clock", "money": "coin", "gold": "coin", "metal": "gear",
    "bee": "bug", "ant": "bug", "insect": "bug", "butterfly": "bug", "spider": "bug",
    "snake": "snake", "frog": "frog",
}
SHAPES = {stem(k): v for k, v in SHAPES.items()}

COLORS = {
    "red": "#d8443a", "orange": "#ec8a2e", "yellow": "#f2c94c", "green": "#5aa64b",
    "blue": "#3d7dd8", "purple": "#8e5cc2", "pink": "#ea7fb0", "brown": "#8a5a36",
    "black": "#2b2b2b", "white": "#f4f1ea", "gray": "#8d8d8d", "grey": "#8d8d8d",
    "gold": "#d4a72c", "silver": "#b8bcc2",
}
# default colour hints per shape (so a sun is usually yellow-ish)
SHAPE_COLOR = {
    "sun": "#f2b632", "star": "#f2d04c", "moon": "#d9d6c8", "planet": "#c9643b", "tree": "#4e9a46",
    "flower": "#e26a8d", "grass": "#6cb04a", "fruit": "#d8443a", "animal": "#9a6b45", "bird": "#4f8ad1",
    "fish": "#3fa3c4", "wave": "#3d7dd8", "rain": "#5b8fd6", "cloud": "#c8cdd6", "mountain": "#8b7d6b",
    "dune": "#d39b5f", "house": "#c0603c", "tower": "#9c8f86", "flag": "#d8443a", "crown": "#e0b23a",
    "note": "#3b3b6b", "guitar": "#b86b2e", "piano": "#2b2b2b", "drum": "#c04a3a", "book": "#7a4fb0",
    "car": "#d0453a", "boat": "#a66a3a", "rocket": "#c8ccd4", "robot": "#9fa7b0", "screen": "#4a5866",
    "gear": "#8d8d8d", "bolt": "#f2c94c", "flame": "#ec6a2e", "bowl": "#d79a4a", "heart": "#e0455a",
    "ball": "#f4f1ea", "brush": "#8e5cc2", "person": "#3b3b3b", "atom": "#3db7a6", "digits": "#3b3b6b",
    "clock": "#c9a24c", "coin": "#d4a72c", "bug": "#3b3b3b", "snake": "#5aa64b", "frog": "#5aa64b",
    "spiral": "#8e5cc2", "snow": "#ffffff", "bridge": "#8a5a36", "blob": "#9a8f80",
}
STYLE_FOR = {
    "confirmed": "bright", "correction": "bright", "partly": "wobbly", "unclear": "wobbly",
    "unverified": "scribbly", "uncheckable": "scribbly", "belief": "scribbly",
    "contradicted": "messy", "dream": "dream",
}


def seed_for(mem_id, text):
    return int(hashlib.sha1(("%s|%s" % (mem_id, text)).encode()).hexdigest()[:8], 16)


def _jitter_color(rng, hexcol, amount):
    """Bozo's colours are slightly off."""
    r, g, b = (int(hexcol[i:i + 2], 16) for i in (1, 3, 5))
    j = lambda v: max(0, min(255, int(v + rng.uniform(-amount, amount))))
    return "#%02x%02x%02x" % (j(r), j(g), j(b))


def spec(mem_id, text, facts, verdict, skill, mood="content", kind="fact"):
    """Build a drawing spec. `skill` 0..1 grows slowly with how much he knows."""
    rng = random.Random(seed_for(mem_id, text))
    style = STYLE_FOR.get("dream" if kind == "dream" else ("correction" if kind == "correction" else verdict), "scribbly")
    words = content_words(text + " " + " ".join(facts or []))
    shapes, colors = [], []
    for w in words:
        if w in SHAPES and SHAPES[w] not in shapes:
            shapes.append(SHAPES[w])
        if w in COLORS:
            colors.append(COLORS[w])
    if not shapes:
        shapes = ["blob"]
    # verified facts give more objects; unverified ones stay sparse
    max_objects = 1 + int(skill * 3) + (1 if style == "bright" else 0)
    shapes = shapes[:max(1, max_objects)]
    wobble = round(max(0.15, 1.0 - skill * 0.7) * (1.6 if style in ("scribbly", "messy") else 1.0), 3)
    jitter = 60 if style == "dream" else (25 if style == "bright" else 40)
    objs = []
    n = len(shapes)
    for i, s in enumerate(shapes):
        base = colors[i] if i < len(colors) else SHAPE_COLOR.get(s, "#9a8f80")
        ang = (i / max(1, n)) * math.tau + rng.uniform(-0.4, 0.4)
        rad = 0 if n == 1 else rng.uniform(0.16, 0.26)
        objs.append({
            "s": s,
            "x": round(0.5 + rad * math.cos(ang), 3),
            "y": round(0.55 + rad * 0.8 * math.sin(ang), 3),
            "r": round(rng.uniform(0.16, 0.24) if n > 1 else rng.uniform(0.26, 0.32), 3),
            "c": _jitter_color(rng, base, jitter),
            "rot": round(rng.uniform(-0.25, 0.25), 3),
        })
    bg = {"bright": "#fbf3de", "wobbly": "#f6efdf", "scribbly": "#efe9dc",
          "messy": "#ece4d6", "dream": "#e9e3f3"}[style]
    return {
        "v": 1,
        "seed": seed_for(mem_id, text),
        "style": style,
        "skill": round(skill, 3),
        "wobble": wobble,
        "bg": bg,
        "objects": objs,
        "scribbles": {"bright": 0, "wobbly": 1, "scribbly": 3, "messy": 7, "dream": 2}[style],
        "sparkles": 3 if style == "bright" and mood == "proud" else 0,
    }


def dream(mem_id, a, b, skill):
    """Mix two drawings into one weird new one."""
    rng = random.Random(seed_for(mem_id, "dream"))
    objs = []
    for o in (a.get("objects") or [])[:2] + (b.get("objects") or [])[:2]:
        o = dict(o)
        o["x"] = round(min(0.85, max(0.15, o["x"] + rng.uniform(-0.2, 0.2))), 3)
        o["y"] = round(min(0.85, max(0.2, o["y"] + rng.uniform(-0.2, 0.2))), 3)
        o["r"] = round(o["r"] * rng.uniform(0.7, 1.4), 3)
        o["rot"] = round(rng.uniform(-0.8, 0.8), 3)
        objs.append(o)
    return {"v": 1, "seed": seed_for(mem_id, "dream"), "style": "dream", "skill": round(skill, 3),
            "wobble": round(max(0.2, 1.0 - skill * 0.6), 3), "bg": "#e9e3f3",
            "objects": objs or [{"s": "spiral", "x": 0.5, "y": 0.55, "r": 0.3, "c": "#8e5cc2", "rot": 0}],
            "scribbles": 2, "sparkles": 4}


def skill_for(active_memories):
    """Drawing skill 0..1, growing with log(memories). Slow on purpose."""
    return min(1.0, math.log10(1 + active_memories) / 4.0)
