"""Mood shifts and the shape of his day.

His mood is still worked out from his needs (engine.Robot.mood). This module
only watches it: when a new mood has lasted MOOD_HOLD_MIN minutes it counts as
a shift, and he notes it with the cause, quoted from what really happened
("content -> lonely: "nobody has visited for 9 hours""). The nightly diary
gets a line with the day's arc ("my day: content, then lonely, then proud").
"""
from . import config

SKIP = ("sleepy",)    # falling asleep isn't news
QUIET = {("proud", "content"), ("sleepy", "content")}   # pride fading and waking up aren't news either
REPEAT_HOURS = 3      # the same shift is noted at most this often


def _hours(sec):
    h = int(sec // 3600)
    return "%d hour%s" % (h, "" if h == 1 else "s") if h < 48 else "%d days" % (h // 24)


def _latest(robot, type_, t, within_h, prefix=""):
    for e in robot.store.events_of(type_, t - within_h * 3600, 20):
        if e["text"].startswith(prefix):
            return e["text"]
    return ""


def cause(robot, new, old, t):
    """What brought the mood on, in his words, from real events and numbers."""
    s = robot.s
    if new == "proud":
        e = _latest(robot, "lesson", t, 2)
        return (e + ", and it checked out") if e else "something I learned checked out"
    if new == "lonely":
        last = s.get("last_visit_at") or s.get("born_at", t)
        return "nobody has visited for %s" % _hours(t - last) if t - last >= 3600 else "it got quiet"
    if new == "muddled":
        e = _latest(robot, "confused", t, 6)
        return e or "too many things don't add up"
    if new == "drained":
        if robot.storm_strength(t):
            return "the dust storm is dimming my solar panel"
        from .engine import is_daylight
        return "my battery ran low" if is_daylight(t) else "the night is long and my battery is low"
    if new == "restless":
        q = (s.get("question") or {}).get("text")
        return ("I keep wondering: " + q) if q else "nobody has taught me anything new for a while"
    if new == "wistful":
        return "watching the sky toward Earth" if s["action"] == "watch_sky" else "the night makes me think of home"
    # content again
    if old == "drained":
        return "my battery is better now"
    if old == "lonely":
        e = _latest(robot, "lesson", t, 1) or _latest(robot, "found", t, 1)
        return e or "someone came by"
    if old == "muddled":
        return "things make more sense now"
    if old == "sleepy":
        return "a new day"
    return "nothing is wrong right now"


def track(robot, t):
    """Call every step. Returns the logged shift text, if any."""
    s = robot.s
    m = robot.mood(t)
    cur = s.get("mood_cur")
    if cur is None:
        s["mood_cur"], s["mood_cand"] = m, None
        return None
    if m == cur:
        s["mood_cand"] = None
        return None
    if s.get("mood_cand") != m:
        s["mood_cand"], s["mood_cand_since"] = m, t
        return None
    if t - s.get("mood_cand_since", t) < config.MOOD_HOLD_MIN * 60:
        return None
    s["mood_cur"], s["mood_cand"] = m, None
    if m in SKIP or (cur, m) in QUIET:
        return None
    last = (s.get("mood_last_logged") or {}).get(m, 0)
    if t - last < REPEAT_HOURS * 3600:
        return None
    recent = [x for x in s.get("mood_shift_times") or [] if t - x < 3600]
    if len(recent) >= config.MOOD_EVENTS_PER_HOUR:
        return None
    s["mood_shift_times"] = recent + [t]
    s.setdefault("mood_last_logged", {})[m] = t
    why = cause(robot, m, cur, t)
    text = '%s → %s: "%s"' % (cur, m, why[:140])
    robot.store.event(t, "mood", text)
    s["mood_shifts"] = s.get("mood_shifts", 0) + 1
    return text


def arc(events):
    """['content', 'lonely', 'proud'] from a day's mood events (oldest first)."""
    out = []
    for e in events:
        try:
            a, rest = e["text"].split(" → ", 1)
            b = rest.split(":", 1)[0]
        except ValueError:
            continue
        if not out:
            out.append(a)
        if b != out[-1]:
            out.append(b)
    return out


def arc_line(moods_):
    if len(moods_) < 2:
        return ""
    if len(moods_) > 6:
        moods_ = moods_[:3] + ["..."] + moods_[-2:]
    return "my day: " + ", then ".join(moods_) + "."
