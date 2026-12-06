"""Bad days: now and then he wakes up grumpy for no reason, and visitors can cheer him up
(added 2026-12-06 at the owner's request).

* Each day (after his first few) has a small chance (BAD_DAY_CHANCE) to be a
  grumpy one, decided when the day starts. On a grumpy day, while he's awake and
  nothing worse is wrong (a flat battery, muddle, fear), his mood is "grumpy" and
  his thoughts grumble.
* Kind words in the chat ("cheer up!", "you're great", a joke...) count as a cheer,
  at most two from the same visitor. CHEERS_NEEDED cheers lift it. A coffee at Tim
  Bolts or a visit from Nimbus count as one each. Otherwise it wears off by
  BAD_DAY_ENDS o'clock.

No fuel, no memories, no progress.
"""
import re

from . import config, life_clock

CHEER = re.compile(r"\b(cheer up|chin up|smile|you'?re (great|awesome|the best|amazing|cool|lovely|wonderful|my friend)|"
                   r"you are (great|awesome|the best|amazing|cool|lovely|wonderful|my friend)|i like you|love you|hugs?|"
                   r"good (robot|bot|boy)|well done|it'?s ok(ay)?|it will be ok|don'?t be (sad|grumpy)|be happy|"
                   r"here'?s a joke|knock knock|high five|you can do it|proud of you)\b", re.I)
THOUGHTS = ["hmph.", "everything is too sandy today.", "I don't want to. I don't know what, but I don't want to.",
            "my bolts are on the wrong way round today.", "grumble grumble.", "even the sky is annoying today.",
            "don't look at me. I'm having a day."]
LIFTED = ["ok. ok! I feel better now. thank you.", "you made my bad day go away. *happy beeps*",
          "I'm not grumpy any more. I don't even remember why I was."]
STILL = ["thanks. I'm still a bit grumpy. but less.", "hmph. that helped a little.", "...ok, that was nice. a bit."]


def _today(robot, t):
    from .engine import day_key
    s = robot.s
    d = day_key(t)
    b = s.get("bad")
    if not b or b.get("day") != d:
        old_enough = t - life_clock.since(s) >= config.BAD_DAY_FROM_DAY * 86400
        on = old_enough and robot.rng.random() < config.BAD_DAY_CHANCE
        b = s["bad"] = {"day": d, "on": on, "cheers": 0, "by": {}, "lifted": None}
        if on:
            s["bad_days"] = s.get("bad_days", 0) + 1
            robot.store.event(t, "badday", "woke up grumpy today. I don't know why.")
    return b


def active(s, t):
    from .engine import hour
    b = s.get("bad")
    return bool(b and b.get("on") and not b.get("lifted") and hour(t) < config.BAD_DAY_ENDS and s.get("action") != "sleep")


def step(robot, t):
    b = _today(robot, t)
    if b["on"] and not b["lifted"] and not active(robot.s, t) and robot.s.get("action") != "sleep":
        b["lifted"] = "evening"


def is_cheer(text, kind):
    return bool(CHEER.search(text or "")) or kind in ("nice", "jokes")


def cheer(robot, who, t, by_self=""):
    """A cheer: from a visitor (by hash) or from his own day (coffee, Nimbus). Returns a line or ''."""
    s = robot.s
    if not active(s, t):
        return ""
    b = s["bad"]
    key = (who or "")[:16] or by_self
    if b["by"].get(key, 0) >= 2:
        return robot.rng.choice(STILL)
    b["by"][key] = b["by"].get(key, 0) + 1
    b["cheers"] += 1
    if b["cheers"] >= config.CHEERS_NEEDED:
        b["lifted"] = by_self or "visitors"
        s["loneliness"] = max(0.0, s["loneliness"] - 10)
        robot.store.event(t, "cheer", "I was grumpy, but %s cheered me up." % (
            "a cup of warm oil" if by_self == "cafe" else "Nimbus" if by_self == "nimbus" else "my visitors"))
        return robot.rng.choice(LIFTED)
    return robot.rng.choice(STILL)


def thought(robot):
    return robot.rng.choice(THOUGHTS)


def public(s, t):
    b = s.get("bad") or {}
    return {"grumpy": active(s, t), "cheers": b.get("cheers", 0) if active(s, t) else 0,
            "needed": config.CHEERS_NEEDED, "lifted": b.get("lifted") if b.get("on") else None}
