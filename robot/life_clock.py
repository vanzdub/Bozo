"""When the 2026-12-06 features started for this robot.

A new Bozo starts them when he wakes up. A Bozo who was already running when the
update arrived starts them on the day of the update, so the workshop, the first
mail, the first upgrade vote and the first signal still come one by one over his
next weeks, instead of all on the first day (the owner's rule: slow growth).
"""


def since(s):
    return s.get("life_since") or s.get("born_at") or 0


def days(s, t):
    return (t - since(s)) / 86400.0
