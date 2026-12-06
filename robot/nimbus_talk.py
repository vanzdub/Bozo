"""Visits with Nimbus you can see: little transcripts of them chatting, trading and arguing
(added 2026-12-06 at the owner's request).

Each visit (either way) adds a short scene to the page: a greeting, a bit of chat from
fixed lines (about the weather, Pip, his shelf, the stars...), now and then a trade (at
most every NIMBUS_TRADE_DAYS: his least favourite shelf thing for one of her odd
instruments) and, if they argued, the argument. Fixed text only; she never teaches
facts. A visit also counts as a cheer on one of his grumpy days.
"""
from . import collection, config

HELLO = [("Bozo", "hello, {n}!"), ("Bozo", "{n}! you're here!"), ("Bozo", "good afternoon, {n}.")]
HER_HELLO = ["good afternoon, Bozo. your antenna is crooked again.", "hello. I was passing. purely for measurements.",
             "Bozo. the wind is from the north-west today. I thought you'd want to know."]
CHAT = [
    [("Bozo", "what are you measuring today?"), ("{n}", "everything. as usual.")],
    [("Bozo", "Pip did a loop-the-loop this morning!"), ("{n}", "I logged it as a small whirlwind.")],
    [("Bozo", "do you want to see my shelf?"), ("{n}", "...the stripy rock is acceptable.")],
    [("Bozo", "I named a star yesterday."), ("{n}", "stars already have names, Bozo."), ("Bozo", "not this one.")],
    [("{n}", "your thermometer is in the shade again."), ("Bozo", "it likes the shade!")],
    [("Bozo", "what's your favourite cloud?"), ("{n}", "the ones that turn up when I said they would.")],
    [("{n}", "I brought you a forecast. printed. laminated."), ("Bozo", "I'll keep it forever.")],
    [("Bozo", "do you ever get lonely over the ridge?"), ("{n}", "I have instruments."), ("{n}", "...sometimes.")],
]
HER_THINGS = ["a scrap of old weather balloon", "a cloud chart she drew herself", "a thermometer that only says \"cold\"",
              "a tiny spare wind cup", "a page from her logbook, all numbers"]
BYE = [("{n}", "I'll be off. the barometer won't read itself."), ("Bozo", "bye, {n}! come back soon!"),
       ("{n}", "goodbye, Bozo. try to keep your antenna straight.")]


def record(robot, t, host, argued=""):
    from . import badday
    s = robot.s
    n = s.get("neighbour") or {}
    name = n.get("nick") if n.get("nick") and robot.rng.random() < 0.3 else n.get("name", config.NEIGHBOUR_NAME)
    rng = robot.rng
    who = lambda w: n.get("name", "Nimbus") if w == "{n}" else w
    lines = [list(rng.choice(HELLO)), [n.get("name", "Nimbus"), rng.choice(HER_HELLO)]]
    for w, x in rng.choice(CHAT):
        lines.append([who(w), x])
    if t - n.get("traded_at", 0) >= config.NIMBUS_TRADE_DAYS * 86400 and collection.shelf(s) and rng.random() < 0.5:
        give = collection.take(robot)
        got = rng.choice(HER_THINGS)
        collection.add(robot, t, "keepsake", got, "nimbus", shine=rng.uniform(0.5, 0.9))
        n["traded_at"] = t
        lines += [["Bozo", "do you want to swap? you can have %s." % (give["nick"] or give["name"])],
                  [n.get("name", "Nimbus"), "hm. fine. you can have %s." % got]]
        robot.store.event(t, "neighbour", "swapped %s with %s for %s." % (give["nick"] or give["name"], n.get("name"), got))
    if argued:
        lines.append(["", argued])
    for w, x in [rng.choice(BYE)]:
        lines.append([who(w), x])
    for l in lines:
        l[1] = l[1].format(n=name)
    scenes = n.setdefault("scenes", [])
    scenes.append({"at": t, "where": "at her weather station" if host else "at his base", "lines": lines[:9]})
    del scenes[:-config.NIMBUS_SCENES]
    badday.cheer(robot, "", t, by_self="nimbus")


def public(s):
    n = s.get("neighbour") or {}
    return [{"at": x["at"], "where": x["where"], "lines": x["lines"]} for x in reversed(n.get("scenes") or [])]
