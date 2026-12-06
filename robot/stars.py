"""The night sky he maps: he names stars and joins them into his own constellations
(added 2026-12-06 at the owner's request).

On a clear night at his sky-watching spot there's a small chance (STAR_CHANCE) he
picks out a new star and names it, at most one a night. Every CONSTELLATION_EVERY
loose stars become a constellation, named after something he remembers (a lesson
that checked out) or, before he knows much, something of his own. Names come from
fixed lists or from his own checked lessons; the positions are his own made-up map,
not a real star chart. Up to STARS_MAX stars: months of nights.
"""
from . import config

FIRST = ["Twinkle", "Blinky", "Old", "Little", "Shy", "Bright", "Wobbly", "Sleepy", "Far", "Tiny", "Lonely", "Happy",
         "Dusty", "Winky", "Brave", "Quiet"]
SECOND = ["Bolt", "Spark", "Button", "Eye", "Lamp", "Bean", "Dot", "Sock", "Wink", "Bell", "Pip", "Bulb", "Rivet", "Marble"]
OWN = ["Bow Tie", "Teapot", "Wrench", "Pip", "Big Antenna", "Kettle", "Sock", "Juggler", "Rocket", "Ice Cream"]


def st(s):
    k = s.get("sky")
    if not k:
        k = s["sky"] = {"stars": [], "groups": [], "night": ""}
    return k


def clear_night(t, storm):
    """Dark and clear enough to see stars: after sunset, no thick dust, fog, ice clouds or flurries."""
    from . import weather
    from .engine import is_daylight
    v = weather.now_view(t)
    return storm < 0.1 and not is_daylight(t) and v["key"] in ("clear", "hazy", "windy")


def finish(robot, t, storm):
    """After watching the sky at night: maybe a new star, maybe a new constellation."""
    from .engine import night_key
    s = robot.s
    k = st(s)
    if not clear_night(t, storm) or k["night"] == night_key(t) or len(k["stars"]) >= config.STARS_MAX:
        return None
    if robot.rng.random() >= config.STAR_CHANCE:
        return None
    k["night"] = night_key(t)
    used = {x["name"] for x in k["stars"]}
    for _ in range(20):
        name = "%s %s" % (robot.rng.choice(FIRST), robot.rng.choice(SECOND))
        if name not in used:
            break
    star = {"id": len(k["stars"]) + 1, "name": name, "x": round(robot.rng.uniform(0.04, 0.96), 3),
            "y": round(robot.rng.uniform(0.06, 0.9), 3), "mag": round(robot.rng.uniform(0.4, 1.0), 2), "at": t}
    k["stars"].append(star)
    robot.store.event(t, "star", "found a new star tonight and named it \"%s\"." % name)
    loose = [x for x in k["stars"] if not any(x["id"] in g["stars"] for g in k["groups"])]
    if len(loose) >= config.CONSTELLATION_EVERY:
        pick = sorted(loose[:config.CONSTELLATION_EVERY], key=lambda x: x["x"])
        gname = _group_name(robot, k)
        k["groups"].append({"name": gname, "stars": [x["id"] for x in pick], "at": t})
        robot.store.event(t, "star", "joined five of my stars with pretend lines. it's a constellation: \"%s\"!" % gname)
    return star


def _group_name(robot, k):
    used = {g["name"] for g in k["groups"]}
    rows = robot.store.memories("forgotten_at IS NULL AND hidden=0 AND kind IN ('fact','correction') AND verdict='confirmed' "
                                "AND length(topic) BETWEEN 3 AND 18", order="RANDOM()", limit=8)
    for m in rows:
        n = "The Great " + m["topic"].title()
        if n not in used and m["topic"].replace(" ", "").isalpha():
            return n
    for n in OWN:
        if "The " + n not in used:
            return "The " + n
    return "The %s %d" % (robot.rng.choice(OWN), len(k["groups"]) + 1)


def public(s):
    k = st(s)
    return {"stars": [{"id": x["id"], "name": x["name"], "x": x["x"], "y": x["y"], "mag": x["mag"]} for x in k["stars"]],
            "groups": [{"name": g["name"], "stars": g["stars"]} for g in k["groups"]]}
