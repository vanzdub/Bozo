"""Upgrades visitors choose: wheels, a headlamp, a better antenna... (added 2026-12-06 at the owner's request).

Slow on purpose: the first vote opens on day UPGRADE_FIRST_DAY, and after that at
most one every UPGRADE_EVERY_DAYS days. A vote offers three upgrades he hasn't got
and stays open UPGRADE_VOTE_DAYS days. Each visitor (by salted hash) has one vote
per round, picked from the fixed list (no free text). When it closes the most
votes win (a tie or no votes at all: he picks the one that fits his days best).

Every upgrade does one small thing to his own activities (numbers in config.py),
never fuel, memories, progress or the rules of his world. With six upgrades and
three weeks between them, a fully kitted Bozo takes about four months.
"""
from . import config, life_clock

CATALOGUE = {
    "wheels": ("a set of chunky wheels", "his treads wear more slowly in the dunes"),
    "headlamp": ("a headlamp", "the dark scares him less, and he can see further into the caves"),
    "antenna": ("a taller antenna", "faint radio signals come through a little more often"),
    "solar_wings": ("fold-out solar wings", "a little more charge from the sun"),
    "dust_brush": ("a little wiper for his eye", "dust storms scratch his eye lens less"),
    "music_box": ("a music box in his chest", "he plays himself a tune when he's lonely"),
}


def st(s):
    u = s.get("upgrades")
    if not u:
        u = s["upgrades"] = {"have": [], "vote": None, "next_at": life_clock.since(s) + config.UPGRADE_FIRST_DAY * 86400}
    return u


def has(s, key):
    return any(h["key"] == key for h in (s.get("upgrades") or {}).get("have", []))


def _left(s):
    got = {h["key"] for h in st(s)["have"]}
    return [k for k in CATALOGUE if k not in got]


def _his_pick(s, options):
    """No votes: he picks what fits his days."""
    f = s.get("fears") or {}
    pw = s.get("parts_wear") or {}
    prefs = []
    if f.get("dark", 0) > 40:
        prefs.append("headlamp")
    if pw.get("treads", 0) > 40:
        prefs.append("wheels")
    if s.get("storms", 0) >= 2:
        prefs.append("dust_brush")
    if s.get("loneliness", 0) > 60:
        prefs.append("music_box")
    prefs += ["solar_wings", "antenna", "wheels", "headlamp", "music_box", "dust_brush"]
    return next(k for k in prefs if k in options)


def step(robot, t):
    """Opens and closes votes on the slow calendar."""
    s = robot.s
    u = st(s)
    v = u.get("vote")
    if v and t >= v["closes"]:
        votes = v["votes"]
        best = max(votes.values()) if votes else 0
        top = [k for k in v["options"] if votes.get(k, 0) == best and best > 0]
        key = robot.rng.choice(sorted(top)) if len(top) == 1 else _his_pick(s, top or v["options"])
        by = "visitors" if best > 0 else "himself"
        u["have"].append({"key": key, "at": t, "by": by, "votes": sum(votes.values())})
        u["vote"] = None
        u["next_at"] = t + config.UPGRADE_EVERY_DAYS * 86400
        name = CATALOGUE[key][0]
        robot.store.event(t, "upgrade", "I got %s! %s. %s" % (
            name, "my visitors chose it" if by == "visitors" else "nobody voted, so I picked it myself",
            CATALOGUE[key][1].replace("his ", "my ").replace(" he ", " I ").replace("he's", "I'm").capitalize() + "."))
        if not robot.catching_up:
            s["thought"] = ("look! %s! I keep looking at it." % name)[:160]
    elif not v and t >= u["next_at"] and _left(s):
        left = _left(s)
        robot.rng.shuffle(left)
        u["vote"] = {"opened": t, "closes": t + config.UPGRADE_VOTE_DAYS * 86400, "options": sorted(left[:3]),
                     "votes": {}, "who": []}
        robot.store.event(t, "upgrade", "I could get an upgrade! visitors can help me choose.")


def vote(robot, who, key, t):
    """One vote per visitor per round. Returns (ok, message)."""
    u = st(robot.s)
    v = u.get("vote")
    if not v:
        return False, "there's no upgrade to choose right now."
    if key not in v["options"]:
        return False, "that's not one of the choices."
    h = (who or "")[:16]
    if not h or h in v["who"]:
        return False, "you already chose this time. thank you!"
    v["who"].append(h)
    del v["who"][:-500]
    v["votes"][key] = v["votes"].get(key, 0) + 1
    return True, "thank you! I'd love %s." % CATALOGUE[key][0]


def tread_factor(s):
    return config.UPGRADE_FX["wheels"] if has(s, "wheels") else 1.0


def public(s, t, who=""):
    u = st(s)
    v = u.get("vote")
    out = {"have": [{"key": h["key"], "name": CATALOGUE[h["key"]][0], "does": CATALOGUE[h["key"]][1], "at": h["at"],
                     "by": h["by"]} for h in u["have"]], "vote": None}
    if v:
        out["vote"] = {"options": [{"key": k, "name": CATALOGUE[k][0], "does": CATALOGUE[k][1]} for k in v["options"]],
                       "closes": v["closes"], "voted": bool(who) and who[:16] in v["who"]}
    return out
