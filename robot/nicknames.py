"""Nicknames: he gives nicknames to visitors, to Pip, to Nimbus and to the things on his shelf
(added 2026-12-06 at the owner's request).

All from fixed word lists (never from visitor text), so nothing to filter.
* A visitor gets one once they're a familiar face (faces.py), from their salted
  hash, so the same visitor always gets the same nickname. He tells them once.
* Pip gets one on about day NICK_PIP_DAY; Nimbus once they're friends (she
  pretends not to like it); a shelf find after NICKNAME_THING_DAYS days.
"""
import hashlib

from . import config, faces, life_clock

ADJ = ["Captain", "Little", "Professor", "Sparky", "Lucky", "Sunny", "Rusty", "Doctor", "Super", "Twinkle", "Busy", "Happy",
       "Brave", "Clever", "Zippy", "Cosmic"]
NOUN = ["Comet", "Bolt", "Pebble", "Rocket", "Teacup", "Gizmo", "Sprocket", "Moonbeam", "Button", "Biscuit", "Crater",
        "Noodle", "Pickle", "Gadget", "Marble", "Dynamo", "Widget", "Starling"]
PIP = ["Pipsqueak", "Zippy", "Little Buzz", "Whirlybird", "Captain Propeller"]
NIMBUS = ["Nimbo", "Cloudy", "Miss Barometer"]
THING = {"rock": ["Rocky", "Mr. Pebbles", "Sir Stone", "Boulderina", "Lumpy", "Pebblina", "Old Crusty", "Sparkles"],
         "bolt": ["Twisty", "Captain Clank", "Screwy Louie", "Nutty", "Shiny Pete", "Sir Rivet", "Wobbles"],
         "seed": ["Sprout", "Little Maybe", "Beanie", "Seedric", "Tiny Tim", "Hopeful"],
         "keepsake": ["Treasure", "Mr. Fancy", "Lucky Charm", "Precious", "Old Faithful", "Shiny"]}


def _h(text):
    return int(hashlib.sha256(text.encode()).hexdigest()[:12], 16)


def for_visitor(who):
    if not who:
        return ""
    n = _h("nick:" + who)
    return "%s %s" % (ADJ[n % len(ADJ)], NOUN[(n // len(ADJ)) % len(NOUN)])


def visitor(robot, who):
    """(nickname, newly given) for a familiar visitor, else ("", False)."""
    if not who or faces.level(robot.store, who) == "new":
        return "", False
    told = robot.s.setdefault("nick_told", [])
    key = who[:16]
    new = key not in told
    if new:
        told.append(key)
        del told[:-500]
    return for_visitor(who), new


def step(robot, t):
    """Once in a while: Pip, Nimbus and shelf finds get their nicknames."""
    s = robot.s
    age = t - life_clock.since(s)
    pet = s.get("pet") or {}
    if pet and not pet.get("nick") and age >= config.NICK_PIP_DAY * 86400:
        pet["nick"] = robot.rng.choice(PIP)
        robot.store.event(t, "nickname", "I've started calling Pip \"%s\". it whirred, so I think it likes it." % pet["nick"])
    n = s.get("neighbour") or {}
    if n.get("met") and not n.get("nick") and n.get("friend", 0) >= 40:
        n["nick"] = robot.rng.choice(NIMBUS)
        robot.store.event(t, "nickname", "I called Nimbus \"%s\" today. she said \"my name is Nimbus\". but she smiled." % n["nick"])
    for it in s.get("shelf") or []:
        if not it.get("nick") and t - it["at"] >= config.NICKNAME_THING_DAYS * 86400:
            used = {x.get("nick") for x in s.get("shelf") or []}
            opts = [x for x in THING[it["kind"]] if x not in used]
            if not opts:     # every name is taken: a "Junior", then a "the Third"...
                opts = [x + sfx for sfx in (" Junior", " the Third", " the Fourth", " the Fifth") for x in THING[it["kind"]]
                        if x + sfx not in used][:6] or THING[it["kind"]]
            it["nick"] = robot.rng.choice(opts)
            robot.store.event(t, "nickname", "%s is called \"%s\" now." % (it["name"].capitalize(), it["nick"]))
            break       # one a day is plenty


def public(s):
    pet = s.get("pet") or {}
    n = s.get("neighbour") or {}
    b = s.get("beetle") or {}
    out = []
    if pet.get("nick"):
        out.append({"who": "Pip", "nick": pet["nick"]})
    if n.get("nick"):
        out.append({"who": "Nimbus", "nick": n["nick"]})
    if b.get("found"):
        out.append({"who": "his beetle-bot", "nick": b.get("name", "")})
    for it in s.get("shelf") or []:
        if it.get("nick"):
            out.append({"who": it["name"], "nick": it["nick"]})
    return out[:16]
