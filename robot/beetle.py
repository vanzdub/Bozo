"""A tiny pet: a beetle-bot he finds under a rock and looks after (added 2026-12-06 at the owner's request).

Different from Pip (a drone he built): the beetle-bot is a little wild thing he finds
on a wander or a trip, from day BEETLE_FROM_DAY. Plain rules:
* It gets hungry (BEETLE_HUNGER a minute). When he tinkers, works at the workshop,
  gardens or wakes up, he gives it a drop of oil if it's peckish.
* A fed, happy beetle riding along eases his loneliness a little (BEETLE_COMFORT).
* Hungry for too long, it wanders off for a while and comes back the next morning
  (nothing bad ever happens to it).
No fuel, memories or progress.
"""
from . import config, life_clock

NAMES = ["Clicky", "Dot", "Bean", "Bitsy", "Scuttle", "Tink", "Button", "Rivet"]
DOING = {"shoulder": "riding on his shoulder", "sun": "sunning itself on a warm rock", "sleep": "asleep in a bolt tin",
         "away": "wandered off somewhere", "follow": "scuttling along behind him", "eat": "sipping a drop of oil"}
FEEDS = ("tinker", "workshop", "garden", "recharge")


def st(s):
    b = s.get("beetle")
    if not b:
        b = s["beetle"] = {"found": False}
    return b


def find(robot, action, t):
    s = robot.s
    b = st(s)
    if b["found"] or action not in ("wander", "explore") or t - life_clock.since(s) < config.BEETLE_FROM_DAY * 86400:
        return False
    if robot.rng.random() >= config.BEETLE_FIND_CHANCE:
        return False
    name = robot.rng.choice(NAMES)
    b.update(found=True, name=name, hunger=30.0, happy=60.0, doing="follow", since=t, away_until=0, fed=0)
    robot.store.event(t, "beetle", "found a tiny beetle-bot under a rock! it clicked at me and followed me home. "
                                   "I'm calling it %s." % name)
    if not robot.catching_up:
        s["thought"] = "a beetle-bot! it's the size of a bolt. hello, %s!" % name
    return True


def step(robot, t, minutes, night):
    s = robot.s
    b = st(s)
    if not b["found"]:
        return
    if b["doing"] == "away":
        if t >= b["away_until"] and not night:
            b["doing"], b["hunger"], b["happy"] = "follow", 50.0, 40.0
            robot.store.event(t, "beetle", "%s came back! it was hiding under the kiosk. I'm so glad." % b["name"])
        return
    b["hunger"] = min(100.0, b["hunger"] + config.BEETLE_HUNGER * minutes)
    b["happy"] = max(0.0, min(100.0, b["happy"] + (0.02 if b["hunger"] < 60 else -0.03) * minutes))
    if b["hunger"] >= 100 and b["happy"] < 10:
        b["doing"] = "away"
        b["away_until"] = t + 18 * 3600
        robot.store.event(t, "beetle", "%s wandered off. I forgot to feed it. I hope it comes back." % b["name"])
        return
    a = s["action"]
    b["doing"] = "sleep" if night or a == "sleep" else "sun" if a == "recharge" else "shoulder" if a in (
        "watch_sky", "ponder", "draw", "browse") else "follow"
    if a != "sleep" and b["happy"] > 40:
        s["loneliness"] += config.BEETLE_COMFORT * minutes


def feed(robot, action, t):
    b = st(robot.s)
    if not b["found"] or b["doing"] == "away" or action not in FEEDS or b["hunger"] < 40:
        return False
    b["hunger"] = 0.0
    b["happy"] = min(100.0, b["happy"] + 25)
    b["fed"] = b.get("fed", 0) + 1
    if robot.rng.random() < 0.25:
        robot.store.event(t, "beetle", "gave %s a drop of oil. it did a happy little spin." % b["name"])
    return True


def public(s):
    b = st(s)
    if not b["found"]:
        return None
    return {"name": b["name"], "doing": DOING.get(b["doing"], b["doing"]), "away": b["doing"] == "away",
            "fed": "hungry" if b["hunger"] > 70 else "peckish" if b["hunger"] > 40 else "full",
            "happy": "very happy" if b["happy"] > 70 else "happy" if b["happy"] > 40 else "a bit sulky",
            "since": b["since"]}
