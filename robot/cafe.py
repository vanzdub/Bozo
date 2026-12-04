"""Tim Bolts: the old coffee kiosk at the edge of his base (added 2026-12-04 at the owner's request).

An original parody, not a real brand: a little automatic kiosk somebody left on
Mars long ago. It still runs on its own power and still pours. It sells a
"double-double" of warm oil (the coffee) and Bolt Bits (little sugared
washers, the snack). It takes Bolt coins from his rewards card.

How it motivates research, in plain rules:

* Finishing a reading session on his own computer, or a stint of looking
  things up at his terminal, puts Bolt coins on his card (a few a day at most).
* When he has enough coins and the kiosk is open, a coffee run scores like any
  other action: more when his battery is low or he feels lonely. The coffee
  and the kiosk's chatty speaker give his battery and his spirits a lift.
* With an empty card, reading and research pull a little harder, because he
  wants to save up for his next coffee.

Coins are pocket money, nothing more: they never touch fuel, memories or his
hidden progress, nobody can give him coins, and the AI can never add any.
"""
from . import config

NAME = "Tim Bolts"
COFFEE = "a double-double oil"
SNACK = "a box of Bolt Bits"

THOUGHTS = [
    "a double-double oil, please! extra warm.", "Bolt Bits! the crunchy washer ones.",
    "the kiosk speaker said \"have a bolty day\". I will try.",
    "warm oil on a cold Mars afternoon. this is the life.",
    "I read a lot of pages for this coffee. worth it.",
    "nobody else is in line. there's never anybody else in line.",
    "the cup is warm. my hands are warm. everything is fine.",
]
SAVING = [
    "one more page and I can get a coffee at Tim Bolts.", "saving up for a double-double. reading helps.",
    "my rewards card is empty. time to read something.",
]


def fresh_card(day):
    return {"day": day, "earned": 0, "visits": 0}


def _card(s, now):
    from .engine import day_key
    d = day_key(now)
    c = s.get("cafe_day")
    if not c or c.get("day") != d:
        c = s["cafe_day"] = fresh_card(d)
    return c


def is_open(now):
    from .engine import hour
    a, b = config.CAFE_HOURS
    return a <= hour(now) < b


def can_go(s, now):
    """The world allows a coffee run: open, he can pay, not too many today, enough battery to roll there."""
    return (is_open(now) and s.get("coins", 0) >= config.COFFEE_PRICE and s["battery"] >= config.CAFE_MIN_BATTERY
            and _card(s, now)["visits"] < config.CAFE_VISITS_PER_DAY)


def score(s, now):
    """How much the rules want a coffee run right now (-9 = not possible)."""
    if not can_go(s, now):
        return -9
    b, lo = s["battery"], s["loneliness"]
    v = 0.02 + (100 - b) / 100 * config.CAFE_PULL_BATTERY + lo / 100 * config.CAFE_PULL_LONELY
    v += min(s.get("coins", 0), 12) * 0.01        # a full card burns a little hole in his pocket
    if now - s.get("cafe_last_at", 0) > config.CAFE_CRAVE_HOURS * 3600:
        v += config.CAFE_CRAVE
    return v


def saving_pull(s):
    """Reading and research pull a little harder while he can't afford a coffee."""
    return config.CAFE_SAVE_PULL if s.get("coins", 0) < config.COFFEE_PRICE else 0.0


def earn(robot, action, now):
    """Finishing research or a reading session puts coins on his card (capped per day)."""
    s = robot.s
    if action == "research":
        n = config.COINS_RESEARCH
    elif action == "browse":
        pages = (s.get("browse") or {}).get("pages", 0)
        n = config.COINS_BROWSE + min(config.COINS_PAGES_MAX, pages // 2)
    else:
        return 0
    c = _card(s, now)
    n = max(0, min(n, config.COINS_PER_DAY - c["earned"]))
    if n:
        c["earned"] += n
        s["coins"] = min(config.COINS_MAX, s.get("coins", 0) + n)
        s["coins_earned"] = s.get("coins_earned", 0) + n
    return n


def visit(robot, now):
    """He rolls up to the kiosk and pays. Returns what he ordered (a list of words)."""
    s = robot.s
    c = _card(s, now)
    c["visits"] += 1
    s["coins"] -= config.COFFEE_PRICE
    order, fx = [COFFEE], dict(config.COFFEE_FX)
    if s["coins"] >= config.SNACK_PRICE and robot.rng.random() < config.SNACK_CHANCE:
        s["coins"] -= config.SNACK_PRICE
        order.append(SNACK)
        for k, v in config.SNACK_FX.items():
            fx[k] = fx.get(k, 0) + v
    for k, v in fx.items():
        s[k] = max(0.0, min(100.0, s[k] + v))
    s["cafe_last_at"] = now
    s["cafe_visits"] = s.get("cafe_visits", 0) + 1
    s["cafe_order"] = {"items": order, "at": now}
    spent = config.COFFEE_PRICE + (config.SNACK_PRICE if len(order) > 1 else 0)
    robot.store.event(now, "cafe", "went to %s for %s (%d coins, %d left)" % (
        NAME, " and ".join(order), spent, s["coins"]))
    return order


def thought(robot):
    return robot.rng.choice(THOUGHTS)


def public(s, now):
    o = s.get("cafe_order") or {}
    return {"name": NAME, "coins": s.get("coins", 0), "open": is_open(now),
            "hours": "%d:00 to %d:00" % config.CAFE_HOURS, "prices": {"coffee": config.COFFEE_PRICE, "snack": config.SNACK_PRICE},
            "order": o.get("items") or [], "order_at": o.get("at", 0)}
