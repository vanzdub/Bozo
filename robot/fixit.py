"""Sprocket's Fix-It Booth: an old automatic repair booth past his solar panel (added 2026-12-04 at the owner's request).

An original place, like Tim Bolts: a dented booth with a big wrench on the
roof, robot arms inside and a slot for Bolt coins, left on Mars by somebody
long ago and still working. When one of his parts is badly worn and he has
enough coins, a service scores like any other action (more the worse the
part). The booth fixes the worst part properly and tunes up the rest.

Repairs at his own bench still work as before: a spare part fixes his worst
part and the rest a little, and with no spare part he can oil a squeaky
joint. His neighbour sometimes tightens something for him too.

Coins are pocket money only (see cafe.py). No fuel, no memories, no progress.
"""
from . import body, config

NAME = config.SHOP_NAME
THOUGHTS = ["the booth's arms are very gentle. for big metal arms.", "it smells of oil and old pennies in here.",
            "a voice in the booth says \"please hold still\". I'm holding so still.",
            "whirr, clank, whirr. that tickles.", "the booth hums an old jingle. I know the words now."]


def is_open(now):
    from .engine import hour
    a, b = config.SHOP_HOURS
    return a <= hour(now) < b


def need(s):
    """How worn his worst part is past the point where he'd go (0..1)."""
    pw = s.get("parts_wear") or {}
    k = body.worst(pw)
    if not k:
        return 0.0
    return max(0.0, (pw[k] - config.SHOP_FROM) / (100 - config.SHOP_FROM))


def can_go(s, now):
    pw = s.get("parts_wear") or {}
    k = body.worst(pw)
    return bool(k and pw[k] >= config.SHOP_FROM and is_open(now) and s.get("coins", 0) >= config.SHOP_PRICE
                and now - s.get("shop_last_at", 0) > config.SHOP_EVERY_DAYS * 86400 and s["battery"] >= 12)


def score(s, now):
    if not can_go(s, now):
        return -9
    return 0.25 + need(s) * config.SHOP_PULL


def visit(robot, now):
    """He pays at the start; the booth does its work while he waits; see finish()."""
    s = robot.s
    s["coins"] -= config.SHOP_PRICE
    s["shop_last_at"] = now
    s["shop_visits"] = s.get("shop_visits", 0) + 1


def finish(robot, now):
    s = robot.s
    pw = s.get("parts_wear") or {}
    k = body.worst(pw)
    if not k:
        return None
    body.fix(pw, k, config.SHOP_FIX_PART, config.SHOP_FIX_ALL)
    s["wear"] = body.overall(pw)
    robot.store.event(now, "repair", "%s fixed %s and tuned up the rest of me (%d coins, %d left)" % (
        NAME, body.BODY_PARTS[k][0].replace("his ", "my "), config.SHOP_PRICE, s.get("coins", 0)))
    return k


def public(s, now):
    return {"name": NAME, "open": is_open(now), "hours": "%d:00 to %d:00" % config.SHOP_HOURS,
            "price": config.SHOP_PRICE, "visits": s.get("shop_visits", 0)}
