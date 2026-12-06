"""Bozo's old body: wear and tear, spare parts, self-repair and glitches.

Plain rules. `wear` (0..100) creeps up all the time and faster in the sand;
it costs a little extra battery and makes glitches likelier. Wandering the
dunes sometimes turns up a spare part; tinkering with one fixes some wear.
Glitches mostly come from a low battery: short visible hiccups (a freeze,
flickering eyes, a stutter) that the page shows for a minute or two.

This is everyday maintenance. The hidden `repairs` progress (from what
visitors teach him) only makes him wear out a little more slowly.
"""
from . import config

# His parts, each wearing out on its own (added 2026-12-04). key: (name, worn words by level, what wears it)
BODY_PARTS = {
    "treads": ("his treads", ["rolling fine", "squeaky", "grinding", "barely turning"]),
    "arm": ("his right arm", ["fine", "stiff", "creaky", "hanging loose"]),
    "neck": ("his neck joint", ["fine", "creaky", "stuck at an angle", "wobbly"]),
    "eye": ("his eye lens", ["clear", "a bit foggy", "scratched", "cloudy"]),
    "voice": ("his voice box", ["fine", "crackly", "buzzy", "half static"]),
    "plates": ("his body plates", ["fine", "a bit rusty", "rusty", "rusted through in places"]),
}
SQUEAKY = ("treads", "arm", "neck")            # joints that oil helps
# extra wear per minute for each part, by what he is doing (on top of the slow wear of age)
PART_USE = {"treads": {"wander": 0.016, "visit": 0.01, "cafe": 0.004, "repair_shop": 0.004, "garden": 0.003,
                       "explore": 0.016, "market": 0.003},
            "arm": {"draw": 0.004, "tinker": 0.003, "garden": 0.004, "sort_racks": 0.002, "workshop": 0.005},
            "neck": {"watch_sky": 0.006, "research": 0.002, "browse": 0.002},
            "eye": {"research": 0.002, "browse": 0.003, "draw": 0.002},
            "voice": {"visit": 0.004, "cafe": 0.003},
            "plates": {}}
STORM_PARTS = ("eye", "plates", "treads")      # dust gets into these

PARTS = ["spring", "bearing", "bolt", "wire", "gear", "lens", "fuse", "hinge", "washer", "cable tie"]
FIXES = ["my squeaky wheel", "my left arm", "a loose wire in my neck", "my eye focus", "my tread",
         "the rattle in my chest", "my head hinge", "a cracked plate on my back"]
GLITCHES = ["freeze", "eyes", "stutter", "static", "spin"]
GLITCH_WORDS = {"freeze": "froze for a moment", "eyes": "my eyes flickered", "stutter": "I stuttered",
                "static": "my voice turned to static", "spin": "my head spun around by itself"}


def condition(wear):
    """Words, never a number."""
    if wear < 25:
        return "in good shape"
    if wear < 50:
        return "a bit squeaky"
    if wear < 75:
        return "rattly"
    return "falling apart"


def fresh_parts(wear=15.0):
    return {k: float(wear) for k in BODY_PARTS}


def overall(pw):
    """His overall wear: the average of his parts, pulled up a little by the worst one."""
    if not pw:
        return 0.0
    vals = list(pw.values())
    return 0.85 * sum(vals) / len(vals) + 0.15 * max(vals)


def part_rates(action, repairs_level, storm=0.0, frost=False):
    """Wear per minute for each part. Averages out close to the old single wear rate."""
    slow = 1 + config.REPAIRS_SLOW_WEAR * repairs_level
    out = {}
    for k in BODY_PARTS:
        r = config.WEAR_PER_MIN + PART_USE[k].get(action, 0.0)
        if k in STORM_PARTS:
            r += config.WEAR_STORM_PER_MIN * 1.5 * storm
        if k == "plates" and frost:
            r += config.FROST_RUST
        out[k] = r / slow
    return out


def part_level(w):
    return 0 if w < 30 else 1 if w < 55 else 2 if w < 80 else 3


def part_words(key, w):
    return BODY_PARTS[key][1][part_level(w)]


def worst(pw):
    return max(pw, key=lambda k: pw[k]) if pw else None


def complaints(pw, limit=3):
    """['his treads are squeaky', ...] for parts that are noticeably worn, worst first."""
    out = []
    for k in sorted(pw, key=lambda k: -pw[k]):
        if part_level(pw[k]) >= 1 and len(out) < limit:
            out.append("%s %s %s" % (BODY_PARTS[k][0], "are" if k in ("treads", "plates") else "is", part_words(k, pw[k])))
    return out


def fix(pw, key, amount, all_amount=0.0):
    """Fix one part a lot and the others a little. Returns how much the worst part improved."""
    before = pw[key]
    pw[key] = max(0.0, pw[key] - amount)
    for k in pw:
        if k != key:
            pw[k] = max(0.0, pw[k] - all_amount)
    return before - pw[key]


def squeaky_joint(pw):
    """The squeakiest joint that oil would help, or None."""
    k = max(SQUEAKY, key=lambda k: pw.get(k, 0))
    return k if pw.get(k, 0) >= config.OIL_FROM else None


def public_parts(pw):
    return [{"key": k, "name": BODY_PARTS[k][0], "words": part_words(k, pw.get(k, 0)), "level": part_level(pw.get(k, 0))}
            for k in BODY_PARTS]


def wear_rate(action, repairs_level, storm=0.0):
    """Wear per minute."""
    r = config.WEAR_PER_MIN + (config.WEAR_SAND_PER_MIN if action == "wander" else 0.0)
    r += config.WEAR_STORM_PER_MIN * storm
    return r / (1 + config.REPAIRS_SLOW_WEAR * repairs_level)


def glitch_chance(battery, wear, minutes):
    p = max(0.0, (config.GLITCH_BATTERY - battery) / config.GLITCH_BATTERY) * config.GLITCH_LOW_BATTERY
    p += max(0.0, (wear - config.GLITCH_WEAR) / (100 - config.GLITCH_WEAR)) * config.GLITCH_WORN
    return min(1.0, p * minutes)


def garble(line, kind, rng):
    """What a glitch does to the words in his thought bubble."""
    if kind == "stutter":
        ws = line.split(" ")
        if ws and ws[0]:
            w = ws[0]
            ws[0] = "%s-%s-%s" % (w[0], w[0], w)
        return " ".join(ws)
    if kind == "static":
        chars = list(line)
        for i in range(len(chars)):
            if chars[i] != " " and rng.random() < 0.2:
                chars[i] = rng.choice("#*~%")
        return "".join(chars) + " *kzzt*"
    if kind == "freeze":
        return line[: max(3, len(line) // 2)] + "... ... ..."
    return line
