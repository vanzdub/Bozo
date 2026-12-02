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
