"""What's on: small happenings in his world, on a fixed calendar.

Some days have one thing on (a meteor shower in the evening, a dust devil
afternoon, a drawing day...). The calendar is worked out from the date alone
(a hash of the day and a fixed seed), so everyone sees the same schedule, it
can be shown a week ahead, and nobody can add, move or hurry an event.

While something is on, the rules give one fitting action a small extra pull
(he is more likely to watch the sky during a meteor shower), he mentions it
when it starts, and the diary and weekly letter remember it. It only nudges
what he does: no need changes of its own, no fuel, no progress.
"""
import hashlib
import time

from . import config

# key: name, (start hour, end hour) of his day, action it pulls toward, pull, what it is, start line, end line
EVENTS = {
    "meteors": ("Meteor shower evening", (19, 22), "watch_sky", 0.45,
                "bits of old comet dust burn up in the thin sky. he likes to count them.",
                "a meteor shower! I'm going to count the shooting stars.", "I counted {n} shooting stars tonight."),
    "phobos": ("Phobos crosses the sky", (18, 21), "watch_sky", 0.3,
               "Mars's little moon Phobos races across the sky, west to east. he waves at it.",
               "Phobos is crossing the sky. hello, little moon!", "Phobos went by. it's so fast."),
    "devils": ("Dust devil afternoon", (13, 17), "wander", 0.35,
               "little whirlwinds dance across the dunes. he likes to roll after them.",
               "dust devils out on the dunes! I want to see them up close.", "the dust devils have gone quiet."),
    "drawing": ("Drawing day", (10, 16), "draw", 0.35,
                "he sets up his easel and draws whatever is on his mind.",
                "it's drawing day. out comes the easel!", "drawing day is over. my hands are all crayon."),
    "reading": ("Quiet reading morning", (8, 12), "browse", 0.3,
                "the warehouse is still, and he reads Wikipedia on his old computer.",
                "a quiet morning for reading. I'll switch on my computer.", "that was a good morning of reading."),
    "bulbs": ("Bulb check", (14, 17), "tinker", 0.3,
              "he tests the old marquee bulbs on his collar, one by one. one has never worked.",
              "bulb check! let's see which of my show lights still work.", "bulb check done. the same one is still out."),
    "tidy": ("Rack tidying day", (10, 15), "ponder", 0.3,
             "he walks along his racks and goes over what he remembers.",
             "rack tidying day. let's see what's on every shelf.", "the racks look tidier now."),
}


def low(name):
    """'Meteor shower evening' -> 'meteor shower evening' (Phobos keeps its capital)."""
    return name if name.startswith("Phobos") else name[0].lower() + name[1:]


def _h(day, extra=""):
    return int(hashlib.sha256((config.WHATSON_SEED + day + extra).encode()).hexdigest()[:8], 16)


def for_day(day, depth=0):
    """The event key on this date ('YYYY-MM-DD'), or None. Pure: same answer for everyone."""
    if (_h(day) % 1000) / 1000.0 >= config.WHATSON_CHANCE:
        return None
    keys = sorted(EVENTS)
    key = keys[_h(day, "k") % len(keys)]
    if depth < 12:
        prev = time.strftime("%Y-%m-%d", time.localtime(time.mktime(time.strptime(day, "%Y-%m-%d")) - 86400 + 7200))
        if prev != day and for_day(prev, depth + 1) == key:
            key = keys[(keys.index(key) + 1) % len(keys)]       # never the same thing two days running
    return key


def current(now):
    """(key, event) if something is on right now, else (None, None)."""
    from .engine import day_key, hour
    key = for_day(day_key(now))
    if not key:
        return None, None
    ev = EVENTS[key]
    h = hour(now)
    return (key, ev) if ev[1][0] <= h < ev[1][1] else (None, None)


def pull(now):
    """{action: extra score} while something is on."""
    key, ev = current(now)
    return {ev[2]: ev[3]} if key else {}


def step(robot, t):
    """Note the start and end of today's event (cheap: one hash a step)."""
    s = robot.s
    key, ev = current(t)
    on = s.get("whats_on") or {}
    from .engine import day_key
    if key and on.get("day") != day_key(t):
        s["whats_on"] = {"key": key, "day": day_key(t), "ended": False}
        robot.store.event(t, "whatson", "%s: %s" % (low(ev[0]), ev[5]))
        if not robot.catching_up:
            s["thought"] = ev[5][:160]
    elif not key and on.get("key") and not on.get("ended") and on.get("day") == day_key(t):
        on["ended"] = True
        end = EVENTS[on["key"]][6].format(n=robot.rng.randint(9, 40))
        robot.store.event(t, "whatson", end)


def upcoming(now, days=7):
    """The next week's calendar, for the page."""
    from .engine import day_key, hour
    out = []
    today = day_key(now)
    for i in range(days):
        day = day_key(now + i * 86400)
        key = for_day(day)
        if not key:
            continue
        ev = EVENTS[key]
        a, b = ev[1]
        state = ""
        if day == today:
            h = hour(now)
            state = "on now" if a <= h < b else "later today" if h < a else "earlier today"
        out.append({"key": key, "day": day, "name": ev[0], "from": a, "to": b, "what": ev[4], "state": state,
                    "when": "%s, %02d:00 to %02d:00" % ("today" if day == today else
                                                         "tomorrow" if i == 1 else
                                                         time.strftime("%A", time.strptime(day, "%Y-%m-%d")), a, b)})
    return out


def public(now):
    key, ev = current(now)
    return {"now": {"key": key, "name": ev[0], "what": ev[4]} if key else None,
            "upcoming": upcoming(now)}
