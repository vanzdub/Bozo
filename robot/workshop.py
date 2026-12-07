"""The Rusty Hammer, an old workshop, and the building projects he makes there over many days
(added 2026-12-06 at the owner's request).

Like Tim Bolts, the workshop is an original place with no real brand: an old automatic
workshop somebody left on Mars, with a creaky tool arm ("Hammy") that still hands out
tools. He finds it on about day WORKSHOP_OPEN_DAY. Plain rules:

* Projects come in a fixed order (a swing first, a radio tower much later). Each needs
  some scrap (bits he gathers on wanders and trips) before he can start, and many
  minutes of work. Only WORKSHOP_MIN_PER_DAY minutes a day count, so a swing takes
  about a week and the radio tower over a month of steady work; all seven take months.
* `workshop` is an action scored like the others: open hours, enough battery, a
  project he can work on and time left today.
* A finished project stands in his world and does one small thing (a swing to play
  on, a bridge on the way to the crater, a bench for sky-watching, a radio tower that
  helps him listen). Never fuel, memories or progress toward home.
"""
from . import config, inventions, life_clock

NAME = "the Rusty Hammer"
ARM = "Hammy"
# key: name, minutes of work, scrap needed, what it does once built
PROJECTS = [
    ("swing", "a swing", 240, 3, "he plays on it when he's lonely"),
    ("windchime", "a wind chime", 150, 2, "it tinkles on windy days, and that's nice company"),
    ("bridge", "a little bridge over the gully", 600, 6, "the way to the Big Crater is shorter and safer"),
    ("bench", "a sky-watching bench", 300, 3, "watching the sky is cosier"),
    ("pip_house", "a little house for Pip", 360, 4, "Pip has somewhere to nap out of the dust"),
    ("radio_tower", "a radio tower", 1500, 10, "faint signals come through a little more often"),
    ("sign", "a welcome sign for visitors", 240, 2, "visitors know where his base is"),
]
BY_KEY = {p[0]: p for p in PROJECTS}
DONE = {"swing": "I swung on it until my battery said stop", "windchime": "I hung it by the door. listen!",
        "bridge": "now I can roll over the gully to the Big Crater", "bench": "I sat on it and looked at the sky. perfect",
        "pip_house": "Pip went straight in and fell asleep", "radio_tower": "it's so tall! maybe I'll hear things better now",
        "sign": "it says WELCOME, BOZO'S BASE. the B is a bit wobbly"}
THOUGHTS = ["{arm} handed me a wrench. I said thank you. it creaked.", "measure twice, bolt once.",
            "working on {p}. it's going to be great. I think.", "{arm} dropped the hammer again. we laughed. well, I did.",
            "my {p} is coming along, slowly.", "sawing. sawing. sawing. this takes a long time."]
SCRAP_FROM = {"wander": 1, "explore": 2}
SCRAP_MAX = 14


def st(s):
    w = s.get("workshop")
    if not w:
        w = s["workshop"] = {"found": False, "built": [], "current": None, "scrap": 2, "day": "", "today": 0}
    return w


def built(s, key):
    return key in st(s)["built"]


def is_open(t):
    from .engine import hour
    a, b = config.WORKSHOP_HOURS
    return a <= hour(t) < b


def _next(w):
    for p in PROJECTS:
        if p[0] not in w["built"]:
            return p
    return None


def _day(w, t):
    from .engine import day_key
    d = day_key(t)
    if w["day"] != d:
        w["day"], w["today"] = d, 0


def step(robot, t, minutes):
    s = robot.s
    w = st(s)
    if not w["found"]:
        if t - life_clock.since(s) >= config.WORKSHOP_OPEN_DAY * 86400 and s["action"] == "wander":
            w["found"] = True
            robot.store.event(t, "workshop", "found an old workshop behind the dunes. the sign says \"%s\". "
                                             "there's a tool arm inside called %s, and it still works!" % (NAME.upper()[4:], ARM))
            if not robot.catching_up:
                s["thought"] = "a whole workshop! with a tool arm! I'm going to build something."
        return
    _day(w, t)
    own = inventions.st(s)["current"]
    if s["action"] == "workshop" and (w["current"] or own) and w["today"] < config.WORKSHOP_MIN_PER_DAY:
        n = min(minutes, config.WORKSHOP_MIN_PER_DAY - w["today"])
        w["today"] += n
        if w["current"]:
            w["current"]["done"] += n
        else:
            inventions.work(s, n)


def can_work(s, t):
    w = st(s)
    if not w["found"] or not is_open(t) or s["battery"] < 30:
        return False
    _day(w, t)
    if w["today"] >= config.WORKSHOP_MIN_PER_DAY:
        return False
    if w["current"] or inventions.st(s)["current"]:
        return True
    p = _next(w)
    return bool(p and w["scrap"] >= p[3]) or inventions.can_start(s, w)


def score(s, t, storm):
    if not can_work(s, t) or storm > 0.6:
        return -9
    busy = st(s)["current"] or inventions.st(s)["current"]
    return config.WORKSHOP_PULL + s["curiosity"] / 100 * 0.25 + (0.1 if busy else 0)


def start(robot, t):
    """At the bench: start the next project if there's none on the go.

    The fixed projects and his own inventions (robot/inventions.py) take turns: after a
    fixed project he tries one of his own ideas, then the next fixed one, and so on."""
    w = st(robot.s)
    v = inventions.st(robot.s)
    if w["current"] or v["current"]:
        return
    p = _next(w)
    fixed_ok = bool(p and w["scrap"] >= p[3])
    if v.get("turn") == "own" or not p:
        if inventions.start(robot, t, w):
            return
    if fixed_ok:
        w["scrap"] -= p[3]
        w["current"] = {"key": p[0], "done": 0, "since": t}
        robot.store.event(t, "workshop", "started building %s at %s." % (p[1], NAME))
    elif inventions.can_start(robot.s, w):
        inventions.start(robot, t, w)


def finish(robot, t):
    s = robot.s
    w = st(s)
    cur = w["current"]
    if not cur:
        if inventions.finish(robot, t):
            inventions.st(s)["turn"] = "fixed"
        return None
    p = BY_KEY[cur["key"]]
    if cur["done"] >= p[2]:
        w["built"].append(p[0])
        w["current"] = None
        inventions.st(s)["turn"] = "own"
        days = max(1, round((t - cur["since"]) / 86400))
        robot.store.event(t, "workshop", "finished my %s! it took %d day%s. %s." % (
            p[1].split(" ", 1)[1], days, "" if days == 1 else "s", DONE[p[0]]))
        s["loneliness"] = max(0.0, s["loneliness"] - 8)
        return p[0]
    return None


def gather(robot, action):
    """Scrap from wanders and trips (a few bits at a time, capped)."""
    w = st(robot.s)
    n = SCRAP_FROM.get(action, 0)
    if n and w["found"] and robot.rng.random() < 0.6:
        w["scrap"] = min(SCRAP_MAX, w["scrap"] + n)


def thought(robot):
    w = st(robot.s)
    cur = w.get("current")
    own = inventions.thought(robot) if not cur else None
    if own:
        return own
    p = BY_KEY[cur["key"]][1].split(" ", 1)[1] if cur else "something"
    return robot.rng.choice(THOUGHTS).format(arm=ARM, p=p)


def how_far(done, need):
    f = done / float(need)
    return ("just started" if f < 0.15 else "a little way in" if f < 0.4 else "about half done" if f < 0.6
            else "more than half done" if f < 0.85 else "nearly done")


def public(s, t):
    w = st(s)
    cur = w.get("current")
    nxt = _next(w)
    return {"found": w["found"], "name": NAME, "arm": ARM, "open": is_open(t),
            "hours": "%d:00 to %d:00" % config.WORKSHOP_HOURS, "scrap": w["scrap"],
            "current": {"key": cur["key"], "name": BY_KEY[cur["key"]][1], "how_far": how_far(cur["done"], BY_KEY[cur["key"]][2])}
            if cur else None,
            "next": None if cur or not nxt else {"name": nxt[1], "scrap": nxt[3]},
            "own": inventions.public(s),
            "built": [{"key": k, "name": BY_KEY[k][1], "does": BY_KEY[k][4]} for k in w["built"]],
            "working": s.get("action") == "workshop"}
