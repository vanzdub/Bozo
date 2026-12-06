"""His collections: rocks, bolts and seeds he picks up on his own, shown off on a shelf
(added 2026-12-06 at the owner's request).

Different from salvage.py (things *visitors* leave for him): these he finds himself,
from fixed lists, while he wanders, explores, gardens or tinkers. Plain rules:

* A finished wander or trip, sometimes a stint in the greenhouse or at his bench,
  may turn something up (COLLECT_CHANCE), at most COLLECT_PER_DAY a day, so a
  shelf fills over weeks, not hours.
* Every find has a "shine" (how much he likes it). With a full shelf he keeps the
  new one only if he likes it more than his dullest, which he puts back outside.
* After NICKNAME_THING_DAYS on the shelf a find gets a nickname (robot/nicknames.py).

No fuel, no memories, no progress. Finds can be traded at the market or with Nimbus.
"""
from . import config

KINDS = {
    "rock": ["a red pebble", "a stripy rock", "a rock shaped like a boot", "a shiny black stone", "a rock with a hole in it",
             "a pebble that looks like a face", "a heavy little rock", "a rock that sparkles in the sun",
             "a flat skipping stone", "a rock shaped like a heart", "a dusty blue pebble", "a round rock, nearly perfect"],
    "bolt": ["a bent bolt", "a tiny brass screw", "a big rusty nut", "a washer with a star stamped on it", "a gold-coloured bolt",
             "a hex bolt with a smiley scratched on it", "a spring that still boings", "a very small gear",
             "a rivet like one of his own", "a wing nut", "a bolt with a tiny flag sticker"],
    "seed": ["a seed like a tiny moon", "a stripy seed", "a seed with fluffy wings", "a seed that rattles", "a flat brown seed",
             "a seed shaped like a teardrop", "a seed with a hook on it", "a seed nobody can name"],
    # keepsakes only come from mail, the market, Nimbus and old things a storm uncovers
    "keepsake": ["a little keepsake"],
}
WORDS = {"rock": "rocks", "bolt": "bolts and bits", "seed": "seeds", "keepsake": "keepsakes"}
WHERE = {"wander": "in the dunes", "explore": "on a long trip", "garden": "in the greenhouse", "tinker": "under his bench",
         "market": "at the market", "nimbus": "from Nimbus", "mail": "in a parcel", "storm": "after a dust storm"}
KIND_FOR = {"wander": ("rock", "rock", "bolt", "seed"), "explore": ("rock", "rock", "bolt"),
            "garden": ("seed",), "tinker": ("bolt",)}


def shelf(s):
    return s.setdefault("shelf", [])


def add(robot, t, kind, name=None, where="wander", shine=None):
    """Put a new thing on his shelf. Returns the item, or None if he put it back."""
    s = robot.s
    items = shelf(s)
    s["shelf_next"] = s.get("shelf_next", 0) + 1
    it = {"id": s["shelf_next"], "kind": kind, "name": name or robot.rng.choice(KINDS[kind]),
          "at": t, "where": WHERE.get(where, where), "shine": round(shine if shine is not None else robot.rng.random(), 2),
          "nick": ""}
    if len(items) >= config.SHELF_MAX:
        dull = min(items, key=lambda x: x["shine"])
        if dull["shine"] >= it["shine"]:
            return None
        items.remove(dull)
        robot.store.event(t, "shelf", "put %s back outside to make room on my shelf." % (dull["nick"] or dull["name"]))
    items.append(it)
    return it


def find(robot, action, t):
    """After an action: maybe he spots something worth keeping."""
    from .engine import day_key
    s = robot.s
    chance = config.COLLECT_CHANCE.get(action, 0)
    if not chance:
        return None
    d = day_key(t)
    c = s.get("collect_day") or {}
    if c.get("day") != d:
        c = s["collect_day"] = {"day": d, "n": 0}
    if c["n"] >= config.COLLECT_PER_DAY or robot.rng.random() >= chance:
        return None
    kind = robot.rng.choice(KIND_FOR[action])
    have = {x["name"] for x in shelf(s)}
    fresh = [n for n in KINDS[kind] if n not in have] or KINDS[kind]
    it = add(robot, t, kind, robot.rng.choice(fresh), action)
    c["n"] += 1
    if it:
        robot.store.event(t, "shelf", "found %s %s. it's going on my shelf." % (it["name"], it["where"]))
    return it


def take(robot, kind=None, dullest=True):
    """Take a thing off the shelf to trade it (his least favourite of that kind)."""
    items = [x for x in shelf(robot.s) if kind is None or x["kind"] == kind]
    if not items:
        return None
    it = min(items, key=lambda x: x["shine"]) if dullest else robot.rng.choice(items)
    robot.s["shelf"].remove(it)
    return it


def favourite(s):
    items = shelf(s)
    return max(items, key=lambda x: (x["shine"], -x["at"])) if items else None


def public(s):
    items = sorted(shelf(s), key=lambda x: x["at"])
    groups = {}
    for x in items:
        groups.setdefault(x["kind"], []).append({"name": x["name"], "nick": x.get("nick", ""), "where": x["where"],
                                                 "at": x["at"], "fav": False})
    fav = favourite(s)
    if fav:
        for x in groups.get(fav["kind"], []):
            if x["name"] == fav["name"] and x["at"] == fav["at"]:
                x["fav"] = True
    return {"groups": [{"kind": k, "title": WORDS[k], "items": groups[k]} for k in ("rock", "bolt", "seed", "keepsake") if k in groups],
            "count": len(items), "room": config.SHELF_MAX}
