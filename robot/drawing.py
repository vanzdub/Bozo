"""Bozo's drawings: a small JSON "spec" per memory, rendered by web/draw.js.

Deterministic: the same memory always gives the same picture (seeded by its
id and text). Built from text facts only; nothing is copied from the web.
Real people are never drawn as likenesses: a person becomes a crude symbolic
stick figure plus the things associated with them (instruments, stage, colours).
"""
import hashlib
import math
import random
import re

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
    "heat": "flame", "food": "bowl", "bread": "bowl", "cheese": "bowl", "eat": "bowl",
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
    "gear": "#8d8d8d", "bolt": "#f2c94c", "flame": "#ec6a2e", "bowl": "#d79a4a", "pizza": "#e8b04a", "mic": "#5a5a66", "heart": "#e0455a",
    "ball": "#f4f1ea", "brush": "#8e5cc2", "person": "#3b3b3b", "atom": "#3db7a6", "digits": "#3b3b6b",
    "clock": "#c9a24c", "coin": "#d4a72c", "bug": "#3b3b3b", "snake": "#5aa64b", "frog": "#5aa64b",
    "spiral": "#8e5cc2", "snow": "#ffffff", "bridge": "#8a5a36", "blob": "#9a8f80",
}
STYLE_FOR = {
    "confirmed": "bright", "correction": "bright", "partly": "wobbly", "unclear": "wobbly",
    "unverified": "scribbly", "uncheckable": "scribbly", "belief": "scribbly",
    "contradicted": "messy", "dream": "dream",
}

# more words (v2). Added after the first table so older words keep their shapes.
MORE = {
    "giraffe": "animal", "zebra": "animal", "rabbit": "animal", "bunny": "animal", "deer": "animal",
    "monkey": "animal", "ape": "animal", "goat": "animal", "camel": "animal", "kangaroo": "animal",
    "hamster": "animal", "squirrel": "animal", "puppy": "animal", "kitten": "animal", "panda": "animal",
    "parrot": "bird", "crow": "bird", "swan": "bird", "flamingo": "bird", "pigeon": "bird",
    "octopus": "fish", "crab": "bug", "turtle": "frog", "lizard": "snake", "dinosaur": "animal",
    "orange": "fruit", "lemon": "fruit", "cherry": "fruit", "grape": "fruit", "pear": "fruit",
    "carrot": "flame", "cake": "bowl", "soup": "bowl", "rice": "bowl", "coffee": "bowl", "tea": "bowl",
    "island": "dune", "beach": "dune", "sand": "dune", "rock": "mountain", "stone": "mountain",
    "sky": "cloud", "wind": "cloud", "ice": "snow", "winter": "snow", "summer": "sun", "day": "sun",
    "night": "moon", "village": "house", "school": "house", "museum": "tower", "palace": "tower",
    "temple": "tower", "pyramid": "mountain", "road": "bridge", "plane": "rocket", "bus": "car",
    "truck": "car", "satellite": "rocket", "telescope": "rocket", "phone": "screen", "internet": "screen",
    "television": "screen", "camera": "screen", "song": "note", "dance": "note", "opera": "note",
    "trumpet": "note", "flute": "note", "letter": "book", "story": "book", "history": "book",
    "science": "atom", "biology": "flower", "medicine": "heart", "doctor": "person", "teacher": "person",
    "artist": "person", "actor": "person", "athlete": "person", "inventor": "person", "astronaut": "rocket",
    "olympic": "ball", "tennis": "ball", "basketball": "ball", "baseball": "ball", "chess": "gear",
    "sleep": "moon", "nap": "moon", "dream": "cloud", "pizza": "pizza", "pie": "pizza", "microphone": "mic", "mic": "mic", "year": "digits", "century": "clock", "hour": "clock", "minute": "clock", "birthday": "heart",
}
for _k, _v in MORE.items():
    SHAPES.setdefault(stem(_k), _v)

# animals get their own features, so a dog isn't drawn like an elephant
FEATURES = {
    "dog": {"ears": "floppy", "tail": "up", "nose": 1}, "puppy": {"ears": "floppy", "tail": "up", "small": 1},
    "cat": {"ears": "pointy", "tail": "curl", "whiskers": 1}, "kitten": {"ears": "pointy", "whiskers": 1, "small": 1},
    "horse": {"neck": 1, "mane": 1, "tail": "long", "legs": "long"}, "zebra": {"neck": 1, "mane": 1, "stripes": 1, "legs": "long"},
    "cow": {"spots": 1, "horns": 1}, "giraffe": {"neck": 2, "spots": 1, "legs": "long"},
    "elephant": {"trunk": 1, "ears": "big", "big": 1}, "lion": {"mane": 2, "tail": "long"},
    "tiger": {"stripes": 1, "ears": "round", "tail": "long"}, "bear": {"ears": "round", "big": 1},
    "panda": {"ears": "round", "patches": 1}, "pig": {"nose": 2, "ears": "pointy", "tail": "curl"},
    "sheep": {"wool": 1}, "mouse": {"ears": "round", "tail": "long", "small": 1},
    "rabbit": {"ears": "long", "small": 1}, "bunny": {"ears": "long", "small": 1},
    "fox": {"ears": "pointy", "tail": "bushy"}, "wolf": {"ears": "pointy", "tail": "bushy"},
    "deer": {"antlers": 1, "legs": "long"}, "goat": {"horns": 1}, "camel": {"hump": 1, "legs": "long"},
    "monkey": {"ears": "round", "tail": "curl"}, "kangaroo": {"ears": "long", "tail": "long"},
    "squirrel": {"tail": "bushy", "small": 1}, "dinosaur": {"neck": 2, "tail": "long", "big": 1},
    "whale": {"spout": 1, "big": 1}, "shark": {"fin": 1}, "dolphin": {"fin": 1},
}
FEATURES = {stem(k): v for k, v in FEATURES.items()}
# a colour that belongs to the thing itself (used when the lesson names no colour)
OWN_COLOR = {
    "elephant": "#9a9a9f", "pig": "#eda0a8", "sheep": "#f1ece0", "lion": "#d49a3c", "tiger": "#ec8a2e",
    "fox": "#d9682e", "panda": "#f1ece0", "zebra": "#f1ece0", "giraffe": "#e2b04a", "mouse": "#9a9a9f",
    "wolf": "#8d8d8d", "whale": "#4f6f9a", "shark": "#8a9aa8", "dolphin": "#7ea6c4", "frog": "#5aa64b",
    "banana": "#f2d04c", "orange": "#ec8a2e", "lemon": "#f2e04c", "grape": "#8e5cc2", "pear": "#b6c94c",
    "apple": "#d8443a", "cherry": "#c0283a", "carrot": "#ec7a2e", "snow": "#ffffff", "moon": "#d9d6c8",
}
OWN_COLOR = {stem(k): v for k, v in OWN_COLOR.items()}
# words that only name a group; used only if nothing more specific is there
GENERIC = {stem(w) for w in ("mammal", "animal", "human", "person", "people", "man", "woman", "species",
                              "thing", "object", "country", "nation", "city", "town", "music", "food", "game",
                              "sport", "machine", "tool", "instrument", "vehicle", "energy", "light", "weather",
                              "space", "time", "word", "language")}
# what a person is known for -> how the stick figure stands and what goes around it.
# Real people are never drawn as likenesses: only a stick figure, a pose and props.
ROLES = {
    "singer": ("sing", ["note"], True), "vocalist": ("sing", ["note"], True), "rapper": ("sing", ["note"], True),
    "songwriter": ("", ["note", "book"], True), "musician": ("", ["guitar", "note"], True),
    "guitarist": ("", ["guitar"], True), "pianist": ("", ["piano"], True), "composer": ("", ["piano", "note"], True),
    "drummer": ("", ["drum"], True), "dancer": ("dance", ["note"], True), "actor": ("wave", ["screen"], True),
    "actress": ("wave", ["screen"], True), "comedian": ("wave", [], True), "magician": ("wave", ["star"], True),
    "physicist": ("", ["atom"], False), "chemist": ("", ["atom"], False), "scientist": ("", ["atom"], False),
    "mathematician": ("", ["digits"], False), "inventor": ("", ["gear"], False), "engineer": ("", ["gear"], False),
    "painter": ("", ["brush"], False), "artist": ("", ["brush"], False), "writer": ("", ["book"], False),
    "author": ("", ["book"], False), "poet": ("", ["book"], False), "novelist": ("", ["book"], False),
    "president": ("wave", ["flag"], False), "politician": ("wave", ["flag"], False), "king": ("", ["crown"], False),
    "queen": ("", ["crown"], False), "emperor": ("", ["crown"], False), "footballer": ("run", ["ball"], False),
    "athlete": ("run", ["ball"], False), "player": ("run", ["ball"], False), "astronaut": ("wave", ["rocket"], False),
    "chef": ("", ["bowl"], False), "explorer": ("run", ["boat"], False), "pilot": ("wave", ["rocket"], False),
    "doctor": ("", ["heart"], False), "teacher": ("", ["book"], False),
}
ROLES = {stem(k): v for k, v in ROLES.items()}
PERSON_HINTS = {stem(w) for w in ("human", "person", "man", "woman", "born", "died")}

VERSION = 4   # bump when the drawing code gets better; old pictures are redrawn once

# where a shape lives in a little scene
SKY = {"sun", "star", "moon", "planet", "spiral", "cloud", "rain", "snow", "bolt", "bird", "rocket"}
WATER = {"fish", "wave", "boat"}
FLOAT = {"note", "mic", "pizza", "heart", "atom", "digits", "clock", "coin", "gear", "book", "screen", "brush", "crown", "ball", "blob"}
NUMBERS = {"two": 2, "three": 3, "four": 4, "five": 5, "many": 3, "several": 3, "lots": 3, "pair": 2, "twin": 2}
BIG = {"big", "giant", "huge", "large", "enormous", "tall", "massive", "biggest", "largest", "tallest"}
SMALL = {"small", "tiny", "little", "short", "smallest", "baby", "mini"}


def seed_for(mem_id, text):
    return int(hashlib.sha1(("%s|%s" % (mem_id, text)).encode()).hexdigest()[:8], 16)


def _jitter_color(rng, hexcol, amount):
    """Bozo's colours are slightly off."""
    r, g, b = (int(hexcol[i:i + 2], 16) for i in (1, 3, 5))
    j = lambda v: max(0, min(255, int(v + rng.uniform(-amount, amount))))
    return "#%02x%02x%02x" % (j(r), j(g), j(b))


def _find(table, word):
    """Look a word up the forgiving way: 'apples', 'tomatoes', 'berries', 'whales'."""
    for cand in (word, word[:-1] if word.endswith("s") else None, word[:-2] if word.endswith("es") else None,
                 stem(word)):
        if cand and cand in table:
            return cand
    return None


def _things(text, facts):
    """[(word, shape, colour or None, count, size)] from the lesson, most important first.

    The lesson's own words come first (its subject leads), each colour word
    paints the thing right after it, a number word repeats it, and big/small
    words scale it. Fact-check words only help when the lesson names nothing
    drawable, and group words ("mammal") only when nothing better is there.
    """
    out, generic = [], []
    color, count, size = None, 1, 1.0
    for raw in re.findall(r"[a-z]+", text.lower()):
        w = _find(SHAPES, raw) or raw
        if w in COLORS:
            color = COLORS[w]
            continue
        if raw in NUMBERS:
            count = NUMBERS[raw]
            continue
        if raw in BIG or raw in SMALL:
            size = 1.25 if raw in BIG else 0.75
            continue
        if w in SHAPES:
            item = (w, SHAPES[w], color, count, size)
            (generic if w in GENERIC else out).append(item)
            color, count, size = None, 1, 1.0
    if not out:
        for raw in re.findall(r"[a-z]+", " ".join(facts or []).lower()):
            w = _find(SHAPES, raw)
            if w and w not in GENERIC:
                out.append((w, SHAPES[w], None, 1, 1.0))
                break
    if re.search(r"\b(1\d{3}|20\d{2})\b", text) and not any(t[1] == "digits" for t in out):
        out.append(("year", "digits", None, 1, 0.8))
    seen, result = set(), []
    for item in out + (generic if not out else []):
        if item[1] not in seen or item[0] in FEATURES:
            seen.add(item[1])
            result.append(item)
    return result


def _with_reading(things, facts, verdict, kind):
    """Mix what he was taught with what he looked up.

    Parts of the lesson his reading doesn't back up get a mark ("?" when he
    couldn't find them, a cross when the lesson didn't check out), and up to one
    or two drawable things from what he read are added, so the picture is his
    idea of both. Returns (things, marks, how many were added).
    """
    if kind == "dream" or not facts or verdict in ("uncheckable", "unverified", "pending", "dream", "belief"):
        return things, {}, 0
    read = set()
    for raw in re.findall(r"[a-z]+", " ".join(facts).lower()):
        read.add(raw)
        read.add(_find(SHAPES, raw) or raw)
    marks = {}
    if verdict in ("confirmed", "partly", "unclear", "contradicted"):
        for t in things[1:] if verdict == "confirmed" else things:   # a confirmed lesson's subject is fine
            if t[0] and t[1] != "digits" and t[0] not in read:
                marks[t[0]] = "x" if verdict == "contradicted" else "q"
    have = {t[0] for t in things}
    # only add things from his reading when it backs the lesson up: an "unclear" match may be the wrong
    # page (a turtle lesson matched a painting called "Bathers with a Turtle" and got paintbrushes)
    want = {"confirmed": 1, "partly": 2, "contradicted": 2}.get(verdict, 0)
    extras = []
    for raw in re.findall(r"[a-z]+", " ".join(facts).lower()):
        w = _find(SHAPES, raw)
        if w and w not in GENERIC and w not in have and len(extras) < want:
            extras.append((w, SHAPES[w], None, 1, 0.9))
            have.add(w)
    kept = [t for t in things if t[0] not in marks]
    marked = [t for t in things if t[0] in marks]
    return kept + extras + marked, marks, len(extras) + len(marked)


_NOT_NAMES = {"in", "on", "at", "it", "its", "this", "that", "these", "there", "when", "if", "my", "our", "we",
              "i", "you", "he", "she", "they", "some", "many", "most", "all", "every", "one", "hey", "hi", "hello"}


def _caption(text, things):
    """A short handwritten label: the lesson's subject, as he understood it."""
    words = re.findall(r"[A-Za-z']+", text)
    names = [n for n in re.findall(r"^(?:[A-Z][a-z]+\s?){1,3}", text)     # a name the lesson starts with
             if n.split()[0].lower() not in _NOT_NAMES]
    if names and text[:1].isupper() and names[0].split()[0].lower() not in NUMBERS and \
            names[0].split()[0].lower() not in COLORS and names[0].strip().lower() not in ("a", "an", "the", "no"):
        name = names[0].strip()
        if name.split()[0].lower() in ("a", "an", "the"):
            name = " ".join(name.split()[1:])
        if name:
            return name[:24].lower()
    if things and things[0][0] not in ("year", ""):
        return things[0][0][:24]
    return " ".join(w.lower() for w in words if len(w) > 2)[:24]


def _person(text, facts):
    """(pose, props, stage) when the lesson is about a person, else None.

    Needs a real hint: a job word ("singer") in the lesson or its fact-check,
    or the fact-check saying it is a human.
    """
    words = [_find(ROLES, w) or stem(w) for w in re.findall(r"[a-z]+", (text + " " + " ".join(facts or [])).lower())]
    roles = [ROLES[w] for w in dict.fromkeys(words) if w in ROLES]
    if not roles and not (PERSON_HINTS & set(words) and re.search(r"[A-Z][a-z]+ [A-Z][a-z]+", text)):
        return None
    pose = next((r[0] for r in roles if r[0]), "")
    if pose == "sing" and any(r[0] == "dance" for r in roles):
        pose = "singdance"
    props = list(dict.fromkeys(p for r in roles for p in r[1]))
    return pose, props, any(r[2] for r in roles)


def _person_spec(rng, text, things, who, style, skill):
    """A stick figure on a little stage or ground, with the things they're known for around them."""
    pose, props, stage = who
    lesson = [t[1] for t in things if t[1] not in ("person", "digits")]
    extra = list(dict.fromkeys([p for p in lesson if p not in props] + props))[:1 + int(skill * 3)]
    objs = [{"s": "person", "x": 0.42, "y": 0.5, "r": 0.34, "c": _jitter_color(rng, "#3b3b3b", 20),
             "rot": round(rng.uniform(-0.05, 0.05), 3), "f": {"pose": pose or "stand"}}]
    if pose in ("sing", "singdance"):
        objs[0]["f"]["mic"] = 1
    spots = [(0.44, 0.09, 0.11), (0.76, 0.3, 0.19), (0.78, 0.62, 0.18), (0.18, 0.3, 0.15)]
    for i, s in enumerate(extra):
        if s == "crown":
            x, y, r = spots[0]
        else:
            x, y, r = spots[1 + (i % 3)] if extra[0] != "crown" or i else spots[1]
            if any(o["x"] == x and o["y"] == y for o in objs):
                x, y, r = spots[1 + ((i + 1) % 3)]
        o = {"s": s, "x": x, "y": y, "r": r, "c": _jitter_color(rng, SHAPE_COLOR.get(s, "#9a8f80"), 25),
             "rot": round(rng.uniform(-0.2, 0.2), 3)}
        objs.append(o)
    year = re.findall(r"\b(1\d{3}|20\d{2})\b", text)
    if year and len(objs) < 5:
        objs.append({"s": "digits", "x": 0.8, "y": 0.12, "r": 0.14, "c": "#3b3b6b", "rot": 0.05, "txt": year[0]})
    scene = {"horizon": 0.8, "water": False, "night": stage, "stage": stage,
             "sky": "#3a2840" if stage else "#bcd7ee", "ground": "#a8743f" if stage else "#c98a5a"}
    return objs, scene


def spec(mem_id, text, facts, verdict, skill, mood="content", kind="fact", things=None):
    """Build a drawing spec. `skill` 0..1 grows slowly with how much he knows."""
    rng = random.Random(seed_for(mem_id, text))
    style = STYLE_FOR.get("dream" if kind == "dream" else ("correction" if kind == "correction" else verdict), "scribbly")
    if things is None:
        # his reading only fills in a picture when it backs the lesson up (an unsure match may be the wrong page)
        things = _things(text, facts if verdict in ("confirmed", "partly", "contradicted") else [])
    own = things
    who = _person(text, facts) if kind != "dream" else None
    if who:
        wobble = round(max(0.15, 1.0 - skill * 0.7) * (1.6 if style in ("scribbly", "messy") else 1.0), 3)
        objs, scene = _person_spec(rng, text, things, who, style, skill)
        return {"v": VERSION, "seed": seed_for(mem_id, text), "style": style, "skill": round(skill, 3), "wobble": wobble,
                "bg": {"bright": "#fbf3de", "wobbly": "#f6efdf", "scribbly": "#efe9dc", "messy": "#ece4d6"}.get(style, "#f6efdf"),
                "scene": scene if skill >= 0.15 else None, "label": _caption(text, things) if skill >= 0.1 else "",
                "objects": objs, "scribbles": {"bright": 0, "wobbly": 0, "scribbly": 1, "messy": 3}.get(style, 0),
                "sparkles": 3 if style == "bright" and mood == "proud" else 0}
    things, marks, extra = _with_reading(things, facts, verdict, kind)
    if not things:
        things = [("", "blob", None, 1, 1.0)]
    # verified facts give more objects; unverified ones stay sparse
    max_objects = 1 + int(skill * 3) + (1 if style == "bright" else 0)
    things = things[:min(5, max(1, max_objects) + extra)]
    wobble = round(max(0.15, 1.0 - skill * 0.7) * (1.6 if style in ("scribbly", "messy") else 1.0), 3)
    jitter = 60 if style == "dream" else (25 if style == "bright" else 40)
    shapes = [t[1] for t in things]
    water = any(s in WATER for s in shapes)
    night = any(s in ("moon", "star") for s in shapes) and "sun" not in shapes
    horizon = 0.72 if not all(s in SKY for s in shapes) else 0.9
    year = (re.findall(r"\b(1\d{3}|20\d{2}|\d{1,3}(?:[.,]\d+)?)\b", text) or [""])[0]
    objs, ground_x = [], []
    ground = [t for t in things if t[1] not in SKY and t[1] not in FLOAT]
    for i, (word, s, col, count, size) in enumerate(things):
        base = col or OWN_COLOR.get(word) or SHAPE_COLOR.get(s, "#9a8f80")
        feats = dict(FEATURES.get(word, {}))
        scale = size * (1.25 if feats.pop("big", 0) else 0.8 if feats.pop("small", 0) else 1.0)
        r = (0.3 if len(things) == 1 else 0.22) * scale * (0.8 if count > 1 else 1.0)
        for k in range(min(count, 4)):
            if s in SKY:
                x, y = rng.uniform(0.2, 0.8), rng.uniform(0.18, 0.32)
            elif s in FLOAT and s not in ("ball",):
                x, y = rng.uniform(0.25, 0.75), rng.uniform(0.35, 0.5)
            else:
                slot = (ground.index(next(t for t in ground if t[0] == word and t[1] == s)) + 0.5) / max(1, len(ground)) \
                    if any(t[1] == s for t in ground) else 0.5
                x = slot + (k - (min(count, 4) - 1) / 2) * r * 0.9 + rng.uniform(-0.04, 0.04)
                y = (0.78 if water and s in WATER else horizon) - r * 0.55
            o = {"s": s, "x": round(min(0.88, max(0.12, x)), 3), "y": round(min(0.9, max(0.12, y)), 3),
                 "r": round(r * rng.uniform(0.92, 1.08), 3), "c": _jitter_color(rng, base, jitter),
                 "rot": round(rng.uniform(-0.15, 0.15), 3)}
            if feats:
                o["f"] = feats
            if s == "digits" and year:
                o["txt"] = year
            if marks.get(word):
                o["m"] = marks[word]     # "q": he couldn't find this part; "x": what he read says otherwise
            objs.append(o)
    bg = {"bright": "#fbf3de", "wobbly": "#f6efdf", "scribbly": "#efe9dc",
          "messy": "#ece4d6", "dream": "#e9e3f3"}[style]
    scene = None
    if style != "dream" and skill >= 0.15:
        scene = {"horizon": horizon, "water": water, "night": night,
                 "sky": "#2b2f55" if night else "#bcd7ee", "ground": "#c98a5a" if not water else "#4f86c6"}
    return {
        "v": VERSION,
        "seed": seed_for(mem_id, text),
        "style": style,
        "skill": round(skill, 3),
        "wobble": wobble,
        "bg": bg,
        "scene": scene,
        "label": _caption(text, own or things) if skill >= 0.1 else "",
        "objects": objs[:8],
        "scribbles": {"bright": 0, "wobbly": 0, "scribbly": 1, "messy": 3, "dream": 1}[style],
        "sparkles": 3 if style == "bright" and mood == "proud" else 0,
    }


def redraw(m, skill=None):
    """A new-style drawing for an old memory, keeping the skill he had when he drew it."""
    old = m.get("drawing") or {}
    if old.get("v", 1) >= VERSION or m.get("kind") == "dream":
        return None
    sk = old.get("skill", 0.3) if skill is None else skill
    return spec(m["id"], m["text"], m.get("facts") or [], m.get("verdict") or "unverified", sk, "content",
                m.get("kind") or "fact")


def dream(mem_id, a, b, many, skill):
    """The dream's picture: the two things in it, drawn the dreamy way (a crowd of the one that was "many").

    a, b: {"draw": shape-table word or None for a person}. Laid out by the same
    rules as his other drawings, so it reads as "a dog and lots of bees", not a jumble.
    """
    def one(th, slot):
        n = 3 if many == slot else 1
        if not th or not th.get("draw"):
            return ("", "person", None, n, 1.0)
        return (th["draw"], SHAPES[th["draw"]], None, n, 1.15 if slot == "a" and many != "a" else 1.0)
    things = [one(a, "a"), one(b, "b")]
    sp = spec(mem_id, "dream", [], "dream", max(skill, 0.34), kind="dream", things=things)
    sp["skill"] = round(skill, 3)
    sp["label"] = "dream" if skill >= 0.1 else ""
    sp["sparkles"] = 4
    return sp


def skill_for(active_memories):
    """Drawing skill 0..1, growing with log(memories). Slow on purpose."""
    return min(1.0, math.log10(1 + active_memories) / 4.0)
