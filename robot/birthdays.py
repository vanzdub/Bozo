"""Birthdays: the day he was found (switched on here) and the day you met him
(added 2026-12-06 at the owner's request).

* His found day: every year on the date he first woke up, he celebrates (an
  event, a cake on the page, a happy lift). Sol milestones (100 sols on Mars...)
  are noticed too.
* The day you met him: from the first day a visitor's salted hash did anything
  (faces.py). On its yearly anniversary, and at 30 and 100 days, he says so the
  next time that visitor chats. Only by hash, never by a typed name.

No fuel, no memories, no progress.
"""
import time

from . import config, mars

CAKE = ["a cake made of a stack of washers, with one bolt for a candle", "a sand cake with a bolt on top",
        "a pretend cake, drawn on the warehouse wall"]


def _ymd(t):
    lt = time.localtime(t)
    return lt.tm_year, lt.tm_mon, lt.tm_mday


def found_years(s, t):
    """How many years old today, if today is his found day; else 0."""
    born = s.get("born_at") or t
    by, bm, bd = _ymd(born)
    y, m, d = _ymd(t)
    return y - by if (m, d) == (bm, bd) and y > by else 0


def step(robot, t):
    """Once a day: his found day and sol milestones."""
    from .engine import day_key
    s = robot.s
    d = day_key(t)
    if s.get("bday_checked") == d:
        return
    s["bday_checked"] = d
    yrs = found_years(s, t)
    if yrs:
        s["party"] = {"day": d, "years": yrs, "cake": robot.rng.choice(CAKE)}
        for k, v in config.FOUND_DAY_FX.items():
            s[k] = max(0.0, min(100.0, s[k] + v))
        robot.store.event(t, "birthday", "it's my found day! %d year%s since I woke up here. I made %s." % (
            yrs, "" if yrs == 1 else "s", s["party"]["cake"]))
    sol = mars.sols_between(s.get("born_at", t), t) + 1
    seen = s.setdefault("sol_seen", [])
    for m in config.SOL_MILESTONES:
        if sol >= m and m not in seen:
            seen.append(m)
            if sol - m <= 2:     # only celebrate it near the day itself
                robot.store.event(t, "birthday", "%d sols on Mars today!%s" % (
                    m, " that's one whole Mars year." if m == 668 else " I counted."))


def party_today(s, t):
    from .engine import day_key
    p = s.get("party")
    return p if p and p.get("day") == day_key(t) else None


def met_line(store, who, t):
    """'happy meeting day!' when today is a visitor's anniversary with him, else ''."""
    if not who:
        return ""
    row = store.one("SELECT MIN(day) AS d FROM visits WHERE hash=?", (who,))
    first = row and row["d"]
    if not first:
        return ""
    y, m, d = (int(x) for x in first.split("-"))
    start = time.mktime((y, m, d, 12, 0, 0, 0, 0, -1))
    days = int((t - start) // 86400) if t > start else 0
    ty, tm, td = _ymd(t)
    if (tm, td) == (m, d) and ty > y:
        n = ty - y
        return "happy meeting day! we met %d year%s ago today." % (n, "" if n == 1 else "s")
    if days in (30, 100, 200):
        return "we met %d days ago today. I remember." % days
    return ""


def public(s, t):
    born = s.get("born_at") or t
    by, bm, bd = _ymd(born)
    p = party_today(s, t)
    sol = mars.sols_between(born, t) + 1
    nxt = next((m for m in config.SOL_MILESTONES if m > sol), None)
    return {"found_day": time.strftime("%B %d", time.localtime(born)).replace(" 0", " "),
            "party": {"years": p["years"], "cake": p["cake"]} if p else None,
            "sol": sol, "next_milestone": nxt}
