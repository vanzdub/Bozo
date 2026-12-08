"""Twenty more things (added 2026-12-06 at the owner's request): one place where the engine
calls the new modules, so engine.py only needs a few hooks.

Him: asking.py, collection.py, fears.py, birthdays.py, reading.py, badday.py, upgrades.py,
nicknames.py (and his voice, which is browser speech on the page: web/speech.js).
His world: workshop.py, nimbus_talk.py, buried.py, stars.py, mail.py, beetle.py, market.py,
places.py, signals.py.

All plain rules with daily caps and slow calendars; none earns fuel, adds lesson memories,
changes verdicts or shows progress toward home.
"""
from . import (badday, beetle, birthdays, buried, collection, config, fears, inventions, mail, market, mirror, nicknames, places,
               reading, signals, stars, upgrades, workshop)

THOUGHTS = {
    "explore": ["off to explore! I packed nothing, because I have no bag.", "a long trip today. I like long trips.",
                "exploring! I'm going to figure something out.", "one more look. there's always something."],
    "market": ["market day! so many robots!", "I'm going to look at every single stall.",
               "Grumbles is here. he never smiles. I'm going to make him smile."],
}


def step(robot, t, minutes, night, daylight, storm):
    s = robot.s
    fears.step(robot, t, minutes, storm, night)
    beetle.step(robot, t, minutes, night)
    workshop.step(robot, t, minutes)
    from .engine import hour
    mirror.observe(robot, t, minutes, hour(t))       # his mood record, for knowing himself (robot/mirror.py)
    if s["minutes"] % 30 == 0 or minutes >= 10:     # the slow calendars don't need every minute
        badday.step(robot, t)
        birthdays.step(robot, t)
        upgrades.step(robot, t)
        nicknames.step(robot, t)
        mail.step(robot, t, daylight, storm)
    if upgrades.has(s, "music_box") and s["loneliness"] > 70 and s["action"] in ("tinker", "watch_sky", "ponder"):
        s["loneliness"] -= 0.04 * minutes             # he plays himself a tune
    if workshop.built(s, "windchime") and not night and s["action"] != "sleep":
        s["loneliness"] -= 0.004 * minutes
    for k in config.NEEDS:
        s[k] = max(0.0, min(100.0, s[k]))


def scores(robot, sc, t, night, day, storm):
    s = robot.s
    sc["shelter"] = fears.score(s, storm)
    sc["explore"] = places.score(s, t, day, storm)
    sc["workshop"] = workshop.score(s, t, storm)
    sc["market"] = market.score(s, t, storm)
    if s.get("scared") == "storms":
        for a in ("wander", "garden", "visit", "watch_sky"):
            if sc.get(a, -9) > -1:
                sc[a] -= 0.3
    if workshop.built(s, "swing") and sc.get("wander", -9) > -1 and s["loneliness"] > 55 and day:
        sc["wander"] += 0.08                          # the swing is outside
    if workshop.built(s, "bench") and sc.get("watch_sky", -9) > -1:
        sc["watch_sky"] += 0.04


def start(robot, pick, t):
    s = robot.s
    if pick == "explore":
        key = places.start(robot, t)
        s["thought"] = robot.rng.choice(THOUGHTS["explore"]) + " (%s)" % places.PLACES[key]["name"]
    elif pick == "market":
        market.start(robot, t)
        s["thought"] = robot.rng.choice(THOUGHTS["market"])
    elif pick == "workshop":
        workshop.start(robot, t)
        s["thought"] = workshop.thought(robot)
    elif pick == "shelter":
        s["thought"] = fears.thought(robot)
    elif pick == "cafe":
        badday.cheer(robot, "", t, by_self="cafe")


def finish(robot, a, t):
    storm = robot.storm_strength(t)
    collection.find(robot, a, t)
    workshop.gather(robot, a)
    beetle.find(robot, a, t)
    beetle.feed(robot, a, t)
    buried.find(robot, a, t)
    if a == "explore":
        places.finish(robot, t)
    elif a == "workshop":
        workshop.finish(robot, t)
    elif a == "watch_sky":
        stars.finish(robot, t, storm)
        signals.finish(robot, t, storm)


def nightly(robot, t):
    reading.nightly(robot, t)
    inventions.nightly(robot, t)
    mirror.nightly(robot, t)


def thought(robot, line, t):
    """His thought, through his mood of the day and his spelling."""
    s = robot.s
    if s.get("scared") and robot.rng.random() < 0.5:
        line = robot.rng.choice(fears.THOUGHTS[s["scared"]]).format(c=fears.comfort(s))
    elif badday.active(s, t) and robot.rng.random() < 0.4:
        line = badday.thought(robot)
    elif s["action"] in ("ponder", "watch_sky") and robot.rng.random() < 0.15:
        line = mirror.thought(robot) or line          # a thought about himself
    return reading.speak(line, s, robot.rng)


def mood(s, t, base):
    """Scared beats almost everything; a grumpy day colours the calmer moods."""
    if s.get("scared") and base not in ("sleepy", "drained"):
        return "scared"
    if badday.active(s, t) and base in ("content", "restless", "wistful", "lonely"):
        return "grumpy"
    return base


def adjust_fx(s, action, fx):
    if action == "recharge" and upgrades.has(s, "solar_wings") and fx.get("battery"):
        fx = dict(fx)
        fx["battery"] *= config.UPGRADE_FX["solar_wings"]
    if action == "watch_sky" and workshop.built(s, "bench") and fx.get("loneliness"):
        fx = dict(fx)
        fx["loneliness"] *= 1.15
    return fx


def wear(s, rates, storm):
    if "treads" in rates and upgrades.has(s, "wheels"):
        rates["treads"] *= config.UPGRADE_FX["wheels"]
    if storm and "eye" in rates and upgrades.has(s, "dust_brush"):
        rates["eye"] *= config.UPGRADE_FX["dust_brush"]
    return rates


def storm_over(robot, t, kind):
    buried.storm_over(robot, t, kind)


def public(robot, t):
    """The small part /api/state needs (the 3D world and the status strip)."""
    s = robot.s
    w = workshop.st(s)
    return {"built": w["built"], "workshop_found": w["found"], "building": (w.get("current") or {}).get("key", ""),
            "market": market.is_open(t), "mail_rocket": mail.public(s, t)["rocket"], "beetle": beetle.public(s),
            "exploring": places.going(s) or "", "scared": s.get("scared") or "", "grumpy": badday.active(s, t),
            "party": bool(birthdays.party_today(s, t)), "upgrades": [h["key"] for h in upgrades.st(s)["have"]],
            "stars": len(stars.st(s)["stars"])}


def more(robot, t, who=""):
    """Everything for the page's "Him" and "His world" tabs (GET /api/more)."""
    from . import asking, nimbus_talk
    s = robot.s
    return {
        "now": t,
        "him": {"shelf": collection.public(s), "fears": fears.public(s), "birthdays": birthdays.public(s, t),
                "reading": reading.public(s), "badday": badday.public(s, t), "upgrades": upgrades.public(s, t, who),
                "nicknames": nicknames.public(s), "your_nickname": nicknames.visitor(robot, who)[0] if who and
                any(x == who[:16] for x in s.get("nick_told") or []) else "",
                "asked": asking.public(robot), "mirror": mirror.public(s, t)},
        "world": {"workshop": workshop.public(s, t), "nimbus": nimbus_talk.public(s), "buried": buried.public(s),
                  "sky": stars.public(s), "mail": mail.public(s, t), "beetle": beetle.public(s), "market": market.public(s, t),
                  "places": places.public(s), "signals": signals.public(s)},
    }
