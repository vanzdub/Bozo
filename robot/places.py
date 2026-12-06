"""Places to explore: the Big Crater, the Whispering Caves and an old crashed probe, which he
slowly figures out (added 2026-12-06 at the owner's request).

Plain rules:
* `explore` is a long trip (daylight only, a good battery, not in a storm), at most
  EXPLORE_PER_DAY a day, from day EXPLORE_FROM_DAY. He goes where he has found out
  least, with a little whim.
* Each trip is one more look. Each place has a list of things to figure out, and
  the next one needs a few more looks than the last (2, 3, 4...), so the crater
  takes weeks and the probe takes months. Some steps need something first: the
  deep caves need a light (a headlamp or his lamp), the far side of the crater
  needs the bridge he builds at the workshop.
* What he "figures out" is his own childlike guessing, not facts about Mars: the
  public still teaches him everything real. Nothing here is fuel or progress.
"""
from . import config, life_clock

PLACES = {
    "crater": {"name": "the Big Crater", "steps": [
        "a crater! a giant bowl in the ground. I rolled right up to the edge.",
        "I think something very big and fast landed here, a long, long time ago. ouch.",
        "the rocks at the bottom are darker. I counted the rings in the wall. there are a lot.",
        "from the far side you can see my whole base. it looks so small. I waved at it.",
        "there's a smooth patch in the middle where the frost stays longest. I wrote my name in it.",
        "I sat in the middle of the crater and listened. it's the quietest place in the world."],
        "needs": {3: ("bridge", "the far side is past the gully. I need a bridge.")}},
    "caves": {"name": "the Whispering Caves", "steps": [
        "there are caves in the hill! the wind whistles in them, like they're whispering.",
        "the whispering is just the wind. I think. I'm nearly sure.",
        "inside it's cold and dark, and the walls are stripy, like a cake.",
        "there are little crystals on the ceiling. they twinkle when my light touches them.",
        "the cave goes down and down. I found a room shaped like a big bell.",
        "in the bell room, if I hum, the cave hums back.",
        "I left a pebble on a ledge, so the cave knows I was here."],
        "needs": {2: ("light", "it's too dark to go in further. I need a light.")}},
    "probe": {"name": "the old crashed probe", "steps": [
        "a big metal thing, half buried in the sand. it's been here a long time.",
        "it has a dish on top, like my antenna but much bigger.",
        "there are letters on its side, but the dust has rubbed them away.",
        "a little door on its side! inside: wires, like spaghetti.",
        "a metal plate with a picture of a sun and lots of dots. a map? of what?",
        "when the wind blows, the dish still turns, just a tiny bit. like it's looking for something.",
        "I think it was listening to the sky, like me. I'll keep it company sometimes."],
        "needs": {}},
}
ORDER = ("crater", "caves", "probe")
FAR = {"crater": 1.0, "caves": 1.1, "probe": 1.3}    # how tiring the trip is (battery x this)


def st(s):
    p = s.get("places")
    if not p:
        p = s["places"] = {k: {"looks": 0, "step": 0, "visits": 0, "last": 0} for k in ORDER}
        p["_day"], p["_n"], p["_going"] = "", 0, None
    return p


def needs_ok(s, key, step):
    from . import belongings, upgrades, workshop
    need = PLACES[key]["needs"].get(step)
    if not need:
        return True
    if need[0] == "bridge":
        return workshop.built(s, "bridge")
    if need[0] == "light":
        return upgrades.has(s, "headlamp") or belongings.has(s, "lamp")
    return True


def looks_for(step):
    return step + 2


def can_go(s, t, day, storm):
    from .engine import day_key
    p = st(s)
    if t - life_clock.since(s) < config.EXPLORE_FROM_DAY * 86400 or not day or storm > 0.3:
        return False
    if s["battery"] < config.EXPLORE_MIN_BATTERY:
        return False
    if p["_day"] == day_key(t) and p["_n"] >= config.EXPLORE_PER_DAY:
        return False
    return True


def score(s, t, day, storm):
    if not can_go(s, t, day, storm):
        return -9
    return config.EXPLORE_PULL + s["curiosity"] / 100 * 0.45


def start(robot, t):
    from .engine import day_key
    s = robot.s
    p = st(s)
    d = day_key(t)
    if p["_day"] != d:
        p["_day"], p["_n"] = d, 0
    p["_n"] += 1
    w = {k: 1.0 / (1 + p[k]["step"]) + robot.rng.random() * 0.4 for k in ORDER}
    key = max(w, key=w.get)
    p["_going"] = key
    return key


def finish(robot, t):
    s = robot.s
    p = st(s)
    key = p.get("_going")
    if not key:
        return None
    p["_going"] = None
    pl = p[key]
    info = PLACES[key]
    pl["visits"] += 1
    pl["last"] = t
    s["battery"] = max(0.0, s["battery"] - 3 * FAR[key])
    steps = info["steps"]
    if pl["step"] >= len(steps):
        robot.store.event(t, "explore", "went back to %s, just to sit for a while." % info["name"])
        return key
    if not needs_ok(s, key, pl["step"]):
        robot.store.event(t, "explore", "went to %s. %s" % (info["name"], info["needs"][pl["step"]][1]))
        return key
    pl["looks"] += 1
    if pl["step"] == 0 or pl["looks"] >= looks_for(pl["step"]):
        text = steps[pl["step"]]
        pl["step"] += 1
        pl["looks"] = 0
        robot.store.event(t, "explore", "went to %s. %s" % (info["name"], text))
        if not robot.catching_up:
            s["thought"] = text[:160]
    else:
        robot.store.event(t, "explore", "went to %s again. nothing new yet, but I looked very carefully." % info["name"])
    return key


def going(s):
    return (s.get("places") or {}).get("_going") if s.get("action") == "explore" else None


def public(s):
    p = st(s)
    out = []
    for k in ORDER:
        pl, info = p[k], PLACES[k]
        if pl["visits"] == 0 and pl["step"] == 0:
            out.append({"key": k, "name": "???", "found": [], "visits": 0, "stuck": ""})
            continue
        stuck = ""
        if pl["step"] < len(info["steps"]) and not needs_ok(s, k, pl["step"]):
            stuck = info["needs"][pl["step"]][1]
        out.append({"key": k, "name": info["name"], "found": info["steps"][:pl["step"]], "visits": pl["visits"],
                    "stuck": stuck, "more": pl["step"] < len(info["steps"])})
    return {"places": out, "going": going(s)}
