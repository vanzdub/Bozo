"""Market day: travelling robots set up stalls by his base and trade (added 2026-12-06 at the owner's request).

Market days are on a fixed calendar (a hash of the date, like whatson.py), about one
day in MARKET_EVERY, the same for everyone; nobody can add one. The traders are
original characters. On a market day the stalls are up during MARKET_HOURS and
`market` is an action he can choose (once). He makes up to MARKET_TRADES trades,
paying with Bolt coins or swapping a thing from his shelf. What he gets is small: a
tin of oil, seeds for his greenhouse, a curio for his shelf, rarely a spare part.
Coins are pocket money: never fuel, memories or progress.
"""
import hashlib
import time

from . import collection, config

TRADERS = [
    {"key": "rattle", "name": "Old Rattlecase", "what": "a creaky curio cart", "goods": [
        ("a little snow globe with sand in it", "keepsake", 3), ("a music box that plays three notes", "keepsake", 4),
        ("a postcard of a lighthouse", "keepsake", 2), ("a brass compass that points at the kiosk", "keepsake", 3)]},
    {"key": "ohm", "name": "Madame Ohm", "what": "a stall of oils and batteries", "goods": [
        ("a tin of warm oil", "oil", 2), ("a jar of sparkly grease", "oil", 3)]},
    {"key": "sprig", "name": "Sprig", "what": "a tiny gardening bot with a basket of seeds", "goods": [
        ("a packet of bean seeds", "seed", 2), ("a packet of sunflower seeds", "seed", 2)]},
    {"key": "grumbles", "name": "Grumbles", "what": "a big grumpy scrap hauler", "goods": [
        ("a spare part (\"barely used\")", "part", 6), ("a bag of scrap for the workshop", "scrap", 3)]},
]
SAYS = {"rattle": "\"everything's an antique if you wait long enough\"", "ohm": "\"resistance is useless, dearie\"",
        "sprig": "\"plant it and wait! waiting is the trick!\"", "grumbles": "\"no refunds. no smiling.\""}


def is_market_day(t):
    day = time.strftime("%Y-%m-%d", time.localtime(t))
    return int(hashlib.sha256(("bozo-market" + day).encode()).hexdigest()[:8], 16) % config.MARKET_EVERY == 0


def is_open(t):
    from .engine import hour
    a, b = config.MARKET_HOURS
    return is_market_day(t) and a <= hour(t) < b


def next_day(t):
    for i in range(1, 60):
        if is_market_day(t + i * 86400):
            return time.strftime("%Y-%m-%d", time.localtime(t + i * 86400))
    return None


def st(s):
    m = s.get("market")
    if not m:
        m = s["market"] = {"day": "", "trades": [], "went": False}
    return m


def score(s, t, storm):
    from .engine import day_key
    m = st(s)
    if not is_open(t) or storm > 0.4 or (m["day"] == day_key(t) and m["went"]) or s["battery"] < 20:
        return -9
    return config.MARKET_PULL + s["curiosity"] / 100 * 0.2


def start(robot, t):
    """He goes round the stalls: up to MARKET_TRADES trades."""
    from .engine import day_key
    from . import workshop
    s = robot.s
    m = st(s)
    m.update(day=day_key(t), went=True, trades=[])
    rng = robot.rng
    stalls = TRADERS[:]
    rng.shuffle(stalls)
    for tr in stalls:
        if len(m["trades"]) >= config.MARKET_TRADES:
            break
        what, kind, price = rng.choice(tr["goods"])
        if kind == "part" and s.get("parts", 0) >= config.MAX_PARTS:
            continue
        if kind == "scrap" and not workshop.st(s)["found"]:
            continue
        if s.get("coins", 0) >= price:
            s["coins"] -= price
            paid = "%d coins" % price
        else:
            give = collection.take(robot)
            if not give:
                continue
            paid = give["nick"] or give["name"]
        if kind == "keepsake":
            collection.add(robot, t, "keepsake", what, "market", shine=rng.uniform(0.4, 0.95))
        elif kind == "oil":
            s["battery"] = min(100.0, s["battery"] + 8)
        elif kind == "seed":
            g = s.get("garden") or {}
            if g.get("seeds") is not None:
                k = "bean" if "bean" in what else "sunflower"
                g["seeds"][k] = min(config.GARDEN_SEEDS_MAX, g["seeds"].get(k, 0) + 2)
        elif kind == "part":
            s["parts"] = s.get("parts", 0) + 1
        elif kind == "scrap":
            w = workshop.st(s)
            w["scrap"] = min(workshop.SCRAP_MAX, w["scrap"] + 3)
        m["trades"].append({"from": tr["name"], "got": what, "paid": paid})
        robot.store.event(t, "market", "traded %s with %s for %s. %s says %s." % (paid, tr["name"], what, tr["name"], SAYS[tr["key"]]))
    if not m["trades"]:
        robot.store.event(t, "market", "went round the market. I had nothing to trade, so I just looked. that's fun too.")
    return m["trades"]


def public(s, t):
    m = st(s)
    from .engine import day_key
    return {"today": is_market_day(t), "open": is_open(t), "hours": "%d:00 to %d:00" % config.MARKET_HOURS,
            "next": next_day(t), "traders": [{"name": x["name"], "what": x["what"]} for x in TRADERS],
            "trades": m["trades"] if m.get("day") == day_key(t) else [], "last": m["trades"], "last_day": m.get("day", "")}
