"""Habits he notices in himself, learned from repetition (plain rules, no model).

Every day he keeps a tally of what he did in each part of the day. If he spent
at least HABIT_MIN_MINUTES on the same thing in the same part of the day on
HABIT_DAYS different days within HABIT_WINDOW_DAYS, he writes it down as a
habit ("usually watches the sky for Earth in the evening"). A habit pulls him
a little toward that action at that time (HABIT_BONUS). If he hasn't done it
for HABIT_FORGET_DAYS he lets it go. Sleeping and working on lessons are
excluded: those come from the clock and from visitors, not from character.
"""
import time

from . import config

SLOTS = [("early", 5, 9), ("morning", 9, 12), ("midday", 12, 14), ("afternoon", 14, 18),
         ("evening", 18, 22), ("night", 22, 5)]
SLOT_WORDS = {"early": "in the early morning", "morning": "in the morning", "midday": "around midday",
              "afternoon": "in the afternoon", "evening": "in the evening", "night": "late at night"}
# action: (how the page says it, how he says it)
DOING = {
    "draw": ("draws at his easel", "draw at my easel"),
    "research": ("reads at his terminal", "read at my terminal"),
    "ponder": ("thinks things over among the racks", "think things over among the racks"),
    "wander": ("goes wandering in the dunes", "go wandering in the dunes"),
    "watch_sky": ("watches the sky for Earth", "watch the sky for Earth"),
    "tinker": ("tinkers at his bench", "tinker at my bench"),
    "browse": ("browses Wikipedia on his own computer", "browse Wikipedia on my computer"),
    "cafe": ("gets a coffee at Tim Bolts", "get a coffee at Tim Bolts"),
    "garden": ("looks after his plants", "look after my plants"),
    "visit": ("rolls over the ridge to see Nimbus", "roll over the ridge to see Nimbus"),
}
SKIP = ("sleep", "sort_racks", "recharge", "repair_shop", "shelter", "market")   # set by the clock, visitors and the sun, not by character


def slot(h):
    for name, a, b in SLOTS:
        if (a <= h < b) if a < b else (h >= a or h < b):
            return name
    return "night"


def line(action, sl, me=False):
    return "usually %s %s" % (DOING[action][1 if me else 0], SLOT_WORDS[sl])


def _day(t):
    return time.strftime("%Y-%m-%d", time.localtime(t))


def observe(s, t, action, minutes, h):
    """Called every step: add the minutes to today's tally; commit yesterday's when the day changes."""
    today = _day(t)
    tally = s.setdefault("habit_day", {"day": today, "mins": {}})
    if tally["day"] != today:
        commit(s, tally)
        tally = s["habit_day"] = {"day": today, "mins": {}}
    if action in SKIP:
        return
    key = "%s|%s" % (slot(h), action)
    tally["mins"][key] = tally["mins"].get(key, 0) + minutes


def commit(s, tally):
    seen = s.setdefault("habit_seen", {})
    for key, mins in tally["mins"].items():
        if mins >= config.HABIT_MIN_MINUTES:
            days = seen.setdefault(key, [])
            if tally["day"] not in days:
                days.append(tally["day"])


def review(s, t):
    """Nightly: notice new habits, let old ones go. Returns (learned lines, dropped lines)."""
    seen = s.setdefault("habit_seen", {})
    habits = s.setdefault("habits", [])
    window = _day(t - config.HABIT_WINDOW_DAYS * 86400)
    keep_from = _day(t - max(config.HABIT_FORGET_DAYS, config.HABIT_WINDOW_DAYS) * 86400 - 86400)
    for key in list(seen):
        seen[key] = [d for d in seen[key] if d >= keep_from]
        if not seen[key]:
            del seen[key]
    dropped = []
    forget = _day(t - config.HABIT_FORGET_DAYS * 86400)
    for h in list(habits):
        days = seen.get(h["key"], [])
        last = max(days) if days else ""
        if last < forget:
            habits.remove(h)
            dropped.append(line(h["action"], h["slot"], me=True))
        else:
            h["days"] = len([d for d in days if d >= window])
    learned = []
    have = {h["key"] for h in habits}
    ranked = sorted(seen.items(), key=lambda kv: -len([d for d in kv[1] if d >= window]))
    for key, days in ranked:
        n = len([d for d in days if d >= window])
        if key in have or n < config.HABIT_DAYS:
            continue
        sl, action = key.split("|", 1)
        if action not in DOING or sum(1 for h in habits if h["action"] == action) >= 2:
            continue      # at most two times of day per activity, so the list stays varied
        if len(habits) >= config.MAX_HABITS:
            weakest = min(habits, key=lambda h: h.get("days", 0))
            if weakest.get("days", 0) >= n:
                break
            habits.remove(weakest)
            dropped.append(line(weakest["action"], weakest["slot"], me=True))
        h = {"key": key, "action": action, "slot": sl, "line": line(action, sl), "since": t, "days": n}
        habits.append(h)
        have.add(key)
        learned.append(line(action, sl, me=True))
    return learned, dropped


def current(s, h):
    """The actions his habits pull him toward right now."""
    sl = slot(h)
    return [hb["action"] for hb in s.get("habits") or [] if hb["slot"] == sl]
