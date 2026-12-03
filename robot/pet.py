"""Pip, a little scrap drone Bozo built out of spare parts.

Pip has its own small needs (0..100): charge (high is good), dust (high is
bad) and zoom (how much it wants to whizz about). Plain rules pick what it
does next: nap on Bozo's dock at night, sun itself on the solar panel when
low, scout the dunes or play loops around Bozo when it is bursting to zoom,
stay close when Bozo is lonely, otherwise follow him about.

What Pip does to Bozo is deliberately tiny: while it keeps him company or
plays near him his loneliness eases a little (PET_COMFORT), he cleans it when
it gets dusty while he tinkers, and a scouting trip sometimes brings back a
thing a visitor left in the dunes (he still decides whether to keep it).
No fuel, no progress, no memories. Each night Pip writes one line in its own
log, in drone shorthand.
"""
from . import config

DOING = {   # how the page says it
    "follow": "following Bozo around", "close": "staying close to Bozo", "play": "zooming loops around Bozo",
    "scout": "scouting the dunes", "sun": "sunning itself on the solar panel", "nap": "napping on Bozo's dock",
}
FLYING = ("follow", "close", "play", "scout")


def fresh(t):
    return {"name": config.PET_NAME, "charge": 80.0, "dust": 5.0, "zoom": 40.0, "doing": "follow", "left": 15,
            "born_at": t, "day": {}, "log": [], "cleaned": 0, "fetched": 0, "flat": 0}


def ensure(robot, t):
    """Old robots get their drone the first time they run this version."""
    s = robot.s
    if not s.get("pet"):
        s["pet"] = fresh(t)
        robot.store.event(t, "pet", "I put together a little drone out of scraps. I'm calling it %s." % config.PET_NAME)
    return s["pet"]


def _clamp(v):
    return max(0.0, min(100.0, v))


def choose(robot, t, night, daylight):
    s, p = robot.s, robot.s["pet"]
    if p["charge"] < 20:
        pick = "sun" if daylight else "nap"
    elif s["action"] == "sleep" and night:
        pick = "nap"
    elif p["charge"] < 40 and daylight and robot.rng.random() < 0.5:
        pick = "sun"
    elif s["loneliness"] > 60 and s["action"] != "sleep":
        pick = "close"
    elif p["zoom"] > 65 and s["action"] != "sleep":
        pick = "play" if robot.rng.random() < 0.55 or not daylight else "scout"
    elif s["action"] == "sleep":
        pick = "nap"
    else:
        pick = "follow"
    p["doing"] = pick
    p["left"] = robot.rng.randint(*config.PET_MINUTES)


def step(robot, t, minutes, night, daylight, storm):
    """One step of Pip's life. Called from the engine after Bozo's own step."""
    s = robot.s
    p = s.get("pet")
    if not p:
        return
    d = p["doing"]
    if d in FLYING:
        p["charge"] += config.PET_CHARGE_FLY * minutes
    elif d == "sun":
        p["charge"] += (config.PET_CHARGE_SUN * (1 - 0.7 * storm) if daylight else 0) * minutes
    elif d == "nap":
        p["charge"] += config.PET_CHARGE_NAP * minutes
    p["dust"] += (config.PET_DUST_AIR + (config.PET_DUST_SCOUT if d == "scout" else 0)
                  + config.PET_DUST_STORM * storm) * minutes
    p["zoom"] += (config.PET_ZOOM + (config.PET_ZOOM_PLAY if d == "play" else 0)
                  + (config.PET_ZOOM_SCOUT if d == "scout" else 0)) * minutes
    if s["action"] == "tinker" and d != "scout" and (p.get("cleaning") or p["dust"] > config.PET_CLEAN_FROM):
        p["cleaning"] = True          # once he starts, he cleans it properly
        p["dust"] += config.PET_CLEAN * minutes
        if p["dust"] <= 2:
            p["cleaning"] = False
            p["cleaned"] += 1
            _tally(p, "cleaned", 1)
            robot.store.event(t, "pet", "cleaned the dust out of %s's rotors." % p["name"])
    if d in ("close", "play") and s["action"] != "sleep":
        s["loneliness"] = _clamp(s["loneliness"] + config.PET_COMFORT * minutes)
    for k in ("charge", "dust", "zoom"):
        p[k] = _clamp(p[k])
    if p["charge"] <= 0 and d in FLYING:
        p["flat"] += 1
        _tally(p, "flat", 1)
        robot.store.event(t, "pet", "%s ran flat and dropped into the sand. I carried it home." % p["name"])
        p["doing"], p["left"] = "nap", config.PET_MINUTES[1]
        return
    _tally(p, d, minutes)
    p["left"] -= minutes
    if p["left"] <= 0:
        if d == "scout":
            _fetch(robot, t)
        choose(robot, t, night, daylight)


def _tally(p, key, n):
    p.setdefault("day", {})
    p["day"][key] = p["day"].get(key, 0) + n
    w = p.setdefault("week", {})
    w[key] = w.get(key, 0) + n


def _fetch(robot, t):
    """Back from the dunes: maybe Pip carries home something a visitor left there."""
    if robot.rng.random() >= config.PET_FETCH_CHANCE:
        return None
    from . import salvage
    row = robot.store.one("SELECT * FROM salvage WHERE status='waiting' AND place='dunes' AND left_at <= ? "
                          "ORDER BY left_at LIMIT 1", (t,))
    if not row:
        return None
    p = robot.s["pet"]
    p["fetched"] += 1
    _tally(p, "fetched", 1)
    robot.store.event(t, "pet", "%s flew back from the dunes carrying %s." % (p["name"], salvage.OBJECTS.get(row["kind"], "something")))
    return salvage.decide(robot, row, t)


def nightly(robot, t, sol):
    """Pip writes one line in its log (drone shorthand), from its day."""
    p = robot.s.get("pet")
    if not p:
        return ""
    d = p.get("day") or {}
    bits = []
    if d.get("scout"):
        bits.append("scouted dunes %d min" % d["scout"])
    if d.get("play"):
        bits.append("loops round B %d min" % d["play"])
    if d.get("close"):
        bits.append("stayed close, B was lonely")
    if d.get("sun"):
        bits.append("sunbathed on panel")
    if d.get("fetched"):
        bits.append("carried home a thing from the sand")
    if d.get("cleaned"):
        bits.append("B cleaned my rotors")
    if d.get("flat"):
        bits.append("ran flat. B carried me")
    if not bits:
        bits.append("followed B. quiet day")
    status = "charge %s, dust %s" % ("ok" if p["charge"] > 40 else "low, docking for the night", "high" if p["dust"] > 50 else "ok")
    text = ("%s LOG sol %d: " % (p["name"].upper(), sol)) + ". ".join(bits) + ". " + status + ". beep."
    p["log"] = (p.get("log") or [])[-(config.PET_LOG_KEEP - 1):] + [{"at": t, "sol": sol, "text": text}]
    p["day"] = {}
    return text


def week_summary(p):
    """For the weekly letter, then reset."""
    w = (p or {}).get("week") or {}
    if p:
        p["week"] = {}
    return w


def public(s):
    p = s.get("pet")
    if not p:
        return None
    return {"name": p["name"], "doing": p["doing"], "doing_text": DOING.get(p["doing"], p["doing"]),
            "needs": {"charge": round(p["charge"]), "dust": round(p["dust"]), "zoom": round(p["zoom"])},
            "log": list(reversed((p.get("log") or [])[-7:]))}
