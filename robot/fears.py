"""Fears and comforts: dust storms and the dark scare him, and one favourite thing calms him
(added 2026-12-06 at the owner's request).

Plain rules:
* Two fears, 0..100: storms (start FEAR_START) and the dark. A fear above
  FEAR_SCARED_FROM scares him: a storm while he's awake, or being up and out of
  his dock at night with no lamp. While scared his mood is "scared" and his
  thoughts say so.
* His comfort thing is the favourite find on his shelf (robot/collection.py), or,
  before he has one, the little brass bell from his old show trunk. While scared
  he holds it, which eases his loneliness instead of making it worse.
* Getting through a scary spell awake makes him a little braver (FEAR_BRAVER, once a day), never
  below FEAR_MIN: brave after months, never fearless in a day. A headlamp (an
  upgrade visitors can choose) helps with the dark.
* A big storm sends him to shelter in the back of the warehouse (the `shelter`
  action), which also saves battery.

No fuel, no memories, no progress.
"""
from . import collection, config

BELL = "the little brass bell from his show trunk"
THOUGHTS = {
    "storms": ["the wind is so loud. I'm holding {c}.", "I don't like dust storms. I'm being brave. mostly.",
               "the dust is scratching at the walls. {c} helps.", "hiding in the back until the storm goes away."],
    "dark": ["it's very dark out here. {c} is in my hand.", "what was that noise? probably nothing. probably.",
             "I'm not scared of the dark. I'm just careful of it.", "the dark is big tonight."],
}
SHELTER = ["tucked in at the back of the warehouse, under the big shelf, waiting for the storm to pass.",
           "hiding behind the racks. the warehouse creaks in the wind.", "sitting very still in the back, holding {c}."]
WORDS = [(65, "very scared of {x}"), (45, "scared of {x}"), (30, "a bit nervous about {x}"), (0, "mostly brave about {x}")]
NAMES = {"storms": "dust storms", "dark": "the dark"}


def fresh():
    return {k: v for k, v in config.FEAR_START.items()}


def fears(s):
    f = s.get("fears")
    if not f:
        f = s["fears"] = fresh()
    return f


def comfort(s):
    fav = collection.favourite(s)
    if fav:
        return fav.get("nick") or fav["name"].replace("a ", "his ", 1)
    return BELL


def has_light(s):
    from . import upgrades
    return upgrades.has(s, "headlamp")


def scared_of(s, t, storm, night):
    """What scares him right now, or None."""
    f = fears(s)
    if s["action"] == "sleep":
        return None
    if storm > 0.25 and f["storms"] > config.FEAR_SCARED_FROM:
        return "storms"
    dark = f["dark"] - (25 if has_light(s) else 0)
    if night and dark > config.FEAR_SCARED_FROM and s["action"] in ("wander", "explore", "garden", "visit"):
        return "dark"
    return None


def step(robot, t, minutes, storm, night):
    s = robot.s
    now = scared_of(s, t, storm, night)
    was = s.get("scared")
    if now:
        if not was:
            s["scared"] = now
            s["scared_since"] = t
            if not robot.catching_up:
                s["thought"] = robot.rng.choice(THOUGHTS[now]).format(c=comfort(s))[:160]
        s["loneliness"] += config.COMFORT_FX * minutes        # holding his comfort thing helps
        for k, v in config.SCARED_FX.items():
            if k != "loneliness":
                s[k] += v * minutes
    elif was:
        from .engine import day_key
        s["scared"] = None
        f = fears(s)
        brave = s.setdefault("brave_day", {})
        # he really got through it (awake, not by falling asleep), and it counts once a day
        if s["action"] != "sleep" and t - s.get("scared_since", t) >= 15 * 60 and brave.get(was) != day_key(t):
            brave[was] = day_key(t)
            f[was] = max(config.FEAR_MIN, f[was] - config.FEAR_BRAVER)
            s["brave_times"] = s.get("brave_times", 0) + 1
            if robot.rng.random() < 0.3:
                robot.store.event(t, "brave", "the %s is over. I held %s and got through it. a tiny bit braver now." % (
                    "storm" if was == "storms" else "dark", comfort(s)))


def score(s, storm):
    """A big storm sends him to shelter, more the more it scares him."""
    if storm < config.SHELTER_FROM:
        return -9
    f = fears(s)["storms"]
    return storm * config.SHELTER_PULL * (0.5 + f / 100)


def thought(robot):
    return robot.rng.choice(SHELTER).format(c=comfort(robot.s))


def public(s):
    f = fears(s)
    out = []
    for k in ("storms", "dark"):
        v = f[k] - (25 if k == "dark" and has_light(s) else 0)
        w = next(x for at, x in WORDS if v >= at)
        out.append(w.format(x=NAMES[k]))
    return {"fears": out, "comfort": comfort(s), "scared": s.get("scared") or "",
            "scared_of": NAMES.get(s.get("scared") or "", "")}
