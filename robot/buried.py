"""Dust storms bury things, and later he finds them again (added 2026-12-06 at the owner's request).

* When a regional or bigger storm ends, there's a BURY_CHANCE it has buried one of his
  things: something from his shelf, a piece of his current workshop project, or a
  fixed odd thing (Pip's landing pad, his bench cover).
* A big storm also sometimes uncovers something old from before he came (OLD_FIND_CHANCE):
  odd little things that hint at a past nobody explains.
* A finished wander or trip may turn one up (UNBURY_CHANCE): shelf things go back on the
  shelf, old things become keepsakes.
No fuel, memories or progress.
"""
from . import collection, config

ODD = ["Pip's landing pad", "the cover of his tinker bench", "his spare crayon tin", "the kiosk's doormat"]
OLD = ["an old ticket stub that says ADMIT ONE", "a faded poster of a robot in a bow tie, bowing",
       "a rusty little microphone", "a broken marquee bulb, like the ones on his collar",
       "half a sign with big letters: \"...OW TIME\"", "a tin whistle with a dent in it"]


def st(s):
    b = s.get("buried")
    if not b:
        b = s["buried"] = {"under": [], "old_left": list(range(len(OLD)))}
    return b


def storm_over(robot, t, kind):
    s = robot.s
    b = st(s)
    if kind == "local":
        return
    rng = robot.rng
    if rng.random() < config.BURY_CHANCE and len(b["under"]) < 6:
        items = collection.shelf(s)
        if items and rng.random() < 0.5:
            it = rng.choice(items)
            items.remove(it)
            b["under"].append({"what": it["nick"] or it["name"], "item": it, "at": t})
            robot.store.event(t, "buried", "the storm blew %s off my windowsill. it's somewhere under the sand now." % (
                it["nick"] or it["name"]))
        else:
            what = rng.choice(ODD)
            b["under"].append({"what": what, "item": None, "at": t})
            robot.store.event(t, "buried", "the storm buried %s. I'll have to dig for it." % what)
    if b["old_left"] and rng.random() < config.OLD_FIND_CHANCE:
        i = b["old_left"].pop(rng.randrange(len(b["old_left"])))
        b["under"].append({"what": OLD[i], "item": None, "old": True, "at": t})


def find(robot, action, t):
    s = robot.s
    b = st(s)
    if action not in ("wander", "explore") or not b["under"] or robot.rng.random() >= config.UNBURY_CHANCE:
        return None
    x = b["under"].pop(0)
    if x.get("item"):
        collection.shelf(s).append(x["item"])
        robot.store.event(t, "buried", "dug up %s! back on my shelf where it belongs." % x["what"])
    elif x.get("old"):
        collection.add(robot, t, "keepsake", x["what"], "storm", shine=0.97)
        robot.store.event(t, "buried", "the storm uncovered something old: %s. it was here before me. who left it?" % x["what"])
    else:
        robot.store.event(t, "buried", "found %s under the sand! good as new. well, sandy." % x["what"])
    return x


def public(s):
    b = st(s)
    return {"under": [x["what"] for x in b["under"] if not x.get("old")], "mystery": sum(1 for x in b["under"] if x.get("old"))}
