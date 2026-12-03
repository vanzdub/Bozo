"""Small things visitors leave lying around for Bozo to find in his own time.

A visitor picks an object and a place from fixed lists (no free text, so
nothing to filter or abuse). It waits there until he happens to finish an
action at that place; then he picks it up and decides, by plain rules, whether
it goes on his shelf (his hoard) or stays where it was. Things nobody finds for
SALVAGE_LOST_DAYS are covered by the sand. None of this earns fuel.
"""
from . import belongings, config

OBJECTS = {
    "bolt": "a shiny bolt", "marble": "a glass marble", "bottlecap": "a bottle cap", "button": "a button",
    "spring": "a little spring", "toycar": "a toy car", "shell": "a seashell", "key": "an old key",
    "crayon": "a crayon", "bulb": "a light bulb", "flag": "a tiny flag", "pebble": "a smooth pebble",
    # only familiar faces (robot/faces.py) can leave these
    "musicbox": "a tiny music box", "postcard": "a postcard of Earth", "kite": "a paper kite",
    "harmonica": "a harmonica",
}
FAMILIAR_ONLY = ("musicbox", "postcard", "kite", "harmonica")
FRIEND_PLACES = ("dock",)     # only old friends
# words that link an object to things he may have learned about
LINKS = {"bolt": "metal tool", "marble": "glass toy", "bottlecap": "bottle drink", "button": "clothes shirt",
         "spring": "metal machine", "toycar": "car vehicle", "shell": "sea ocean beach", "key": "door lock",
         "crayon": "colour drawing art", "bulb": "light electricity", "flag": "country", "pebble": "rock stone",
         "musicbox": "music song", "postcard": "earth city", "kite": "wind sky", "harmonica": "music instrument"}
# place: (words, actions that bring him there)
PLACES = {
    "door": ("by the warehouse door", ("sort_racks", "research", "ponder", "draw", "browse")),
    "dunes": ("out in the dunes", ("wander",)),
    "panel": ("under the solar panel", ("recharge",)),
    "sky": ("at his sky-watching spot", ("watch_sky",)),
    "bench": ("on his tinker bench", ("tinker",)),
    "dock": ("by his charging dock", ("sleep",)),
}
KEEP_WHY = {
    "taste": "I like {pl}.", "link": "it reminds me of {topic}.", "lonely": "somebody thought of me.",
    "shiny": "it's shiny.", "swap": "I made room for it.",
}
LEAVE_WHY = {"full": "my shelf is full.", "meh": "I don't know what it's for, so I left it for someone else.",
             "taste": "it's not really my thing. I left it where it was."}


def plural(kind):
    w = OBJECTS[kind].split(" ", 1)[1]
    w = w.replace("shiny ", "").replace("glass ", "").replace("little ", "").replace("old ", "") \
         .replace("tiny ", "").replace("smooth ", "").replace("paper ", "").replace(" of Earth", "")
    return w + ("es" if w.endswith("sh") else "s")


def tastes(robot):
    """He likes some things more than others (picked once, from his own random seed)."""
    s = robot.s
    t = s.setdefault("tastes", {})
    for k in OBJECTS:          # things added in newer versions get a taste too
        if k not in t:
            t[k] = round(robot.rng.uniform(-1, 1), 2)
    return t


def allowed(level):
    """(objects, places) a visitor at this familiarity level may use."""
    from . import faces
    r = faces.rank(level)
    objs = [k for k in OBJECTS if r >= 1 or k not in FAMILIAR_ONLY]
    places = [k for k in PLACES if r >= 2 or k not in FRIEND_PLACES]
    return objs, places


def leave(store, kind, place, who, name, now, day, level="new"):
    """A visitor leaves something. Returns (ok, message)."""
    if kind not in OBJECTS or place not in PLACES:
        return False, "pick something from the lists."
    objs, places = allowed(level)
    if kind not in objs:
        return False, "he only takes that from a familiar face. come back on a few more days!"
    if place not in places:
        return False, "only old friends can leave things there."
    mine = store.one("SELECT COUNT(*) AS n FROM salvage WHERE contributor=? AND day=?", (who, day))["n"]
    per_day = config.FAMILIAR_SALVAGE_PER_DAY if level != "new" else config.SALVAGE_PER_VISITOR_PER_DAY
    if mine >= per_day:
        return False, "you've left him plenty today. come back tomorrow?"
    if store.one("SELECT COUNT(*) AS n FROM salvage WHERE day=?", (day,))["n"] >= config.SALVAGE_PER_DAY:
        return False, "lots of people left things today. try again tomorrow."
    if store.one("SELECT COUNT(*) AS n FROM salvage WHERE status='waiting'")["n"] >= config.SALVAGE_MAX_WAITING:
        return False, "there's already a lot lying around for him to find. try again later."
    store.x("INSERT INTO salvage (left_at, day, kind, place, contributor, name, status) VALUES (?,?,?,?,?,?,?)",
            (now, day, kind, place, who, name, "waiting"))
    return True, "you left %s %s. he'll find it in his own time." % (OBJECTS[kind], PLACES[place][0])


def find(robot, action, t):
    """After finishing an action, he may come across something left at that place."""
    store = robot.store
    places = [p for p, (_, acts) in PLACES.items() if action in acts]
    if not places:
        return None
    store.x("UPDATE salvage SET status='lost', found_at=? WHERE status='waiting' AND left_at < ?",
            (t, t - config.SALVAGE_LOST_DAYS * 86400))
    row = store.one("SELECT * FROM salvage WHERE status='waiting' AND left_at <= ? AND place IN (%s) "
                    "ORDER BY left_at LIMIT 1" % ",".join("?" * len(places)), (t,) + tuple(places))
    if not row or robot.rng.random() >= config.SALVAGE_FIND_CHANCE:
        return None
    return decide(robot, row, t)


def decide(robot, row, t):
    s, store, rng = robot.s, robot.store, robot.rng
    kind = row["kind"]
    like = tastes(robot)[kind]
    score = 0.35 + like * 0.4 + rng.uniform(-0.15, 0.15)
    why = "taste" if like > 0.3 else "shiny"
    if s["loneliness"] > 55:
        score += 0.2
        why = "lonely" if like <= 0.3 else why
    topic = ""
    for w in LINKS[kind].split():
        m = store.one("SELECT topic FROM memories WHERE forgotten_at IS NULL AND hidden=0 AND kind='fact' "
                      "AND topic LIKE ? LIMIT 1", ("%" + w + "%",))
        if m:
            topic, why = m["topic"], "link"
            score += 0.15
            break
    hoard = store.q("SELECT id, kind FROM salvage WHERE status='kept' ORDER BY found_at")
    room = belongings.hoard_max(s)
    score -= 0.3 * len(hoard) / room
    keep = score > 0.4
    if keep and len(hoard) >= room:
        tw = tastes(robot)
        worst = min(hoard, key=lambda h: tw.get(h["kind"], 0))
        if tw.get(worst["kind"], 0) < like:
            store.x("UPDATE salvage SET status='left', note=? WHERE id=?", ("he made room on his shelf", worst["id"]))
            why = "swap"
        else:
            keep, why = False, "full"
            from . import wants
            wants.notice(robot, "shelf", t, "my shelf filled up with things people left me")
    if not keep and why not in ("full",):
        why = "taste" if like < -0.2 else "meh"
    note = (KEEP_WHY if keep else LEAVE_WHY)[why].format(pl=plural(kind), topic=topic or "something")
    store.x("UPDATE salvage SET status=?, found_at=?, note=? WHERE id=?",
            ("kept" if keep else "left", t, note, row["id"]))
    for k, v in config.SALVAGE_FIND_FX.items():
        s[k] = max(0.0, min(100.0, s[k] + v))
    who = row["name"] or "a visitor"
    text = "found %s %s, from %s. %s %s" % (OBJECTS[kind], PLACES[row["place"]][0], who,
                                            "keeping it:" if keep else "", note)
    store.event(t, "found", " ".join(text.split()))
    s["thought"] = ("oh! %s! %s" % (OBJECTS[kind], note))[:160]
    return {"id": row["id"], "kind": kind, "kept": keep, "note": note}


def hoard(store):
    return [r["kind"] for r in store.q("SELECT kind FROM salvage WHERE status='kept' ORDER BY found_at")]


def public(store, now, room=None):
    kept = store.q("SELECT * FROM salvage WHERE status='kept' ORDER BY found_at DESC LIMIT ?", (room or config.HOARD_MAX,))
    recent = store.q("SELECT * FROM salvage ORDER BY id DESC LIMIT 12")
    word = {"waiting": "waiting to be found", "kept": "he found it and kept it", "left": "he found it and left it",
            "lost": "the sand covered it"}

    def row(r):
        return {"thing": OBJECTS.get(r["kind"], r["kind"]), "kind": r["kind"], "place": PLACES[r["place"]][0],
                "from": r["name"] or "a visitor", "at": r["left_at"], "found_at": r["found_at"],
                "status": r["status"], "status_text": word.get(r["status"], r["status"]),
                "note": r["note"] or ""}
    return {"hoard": [row(r) for r in kept], "recent": [row(r) for r in recent],
            "objects": [{"id": k, "text": v, "familiar": k in FAMILIAR_ONLY} for k, v in OBJECTS.items()],
            "places": [{"id": k, "text": v[0], "friend": k in FRIEND_PLACES} for k, v in PLACES.items()]}
