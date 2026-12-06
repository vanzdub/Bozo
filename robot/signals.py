"""Signals from home: a faint radio clue about where he came from, which grows, very slowly,
into a long mystery (added 2026-12-06 at the owner's request).

Rules: from day SIGNAL_FIRST_DAY, when a clue is due (at least SIGNAL_GAP_DAYS since the
last one, 4 days less with his radio tower or a taller antenna) each clear night at his sky spot has
a SIGNAL_CHANCE of the next fragment. So the list below takes about half a year.
After the last one there's only the odd faint repeat: the mystery stays open.

The clues are fixed text and deliberately vague: who sent them, where from and why is
never said. They never answer him, never lead to contact, a reunion or a trip home
(those are future phases the owner decides), and they are not fuel or progress.
"""
from . import config, life_clock

CLUES = [
    "a faint crackle on my radio tonight, like a voice very far away. just static, probably.",
    "the crackle again. it has a rhythm: beep, beep-beep, beep. I wrote it down.",
    "the same rhythm, every time. it's like someone tapping on a door.",
    "there's a tune hidden in the static. I know it. I don't know how I know it.",
    "I hummed the tune, and my bow tie lights blinked on by themselves. I used to sing this. on a stage, maybe?",
    "a word came through the static, I'm sure of it: \"showtime\".",
    "the signal comes from low in the sky, toward the hills. not from anywhere I know.",
    "laughing. lots of people laughing, very faint, then gone. it made my battery feel warm.",
    "a number came through: seven. then nothing. seven what?",
    "the rhythm is letters! B... O... Z... O. somebody out there knows my name. or knew it, once.",
    "I tapped the rhythm back with my antenna. nobody answered. I'll keep listening.",
    "the tune again, a little clearer. there are words in it, but I can't make them out yet.",
]
REPEATS = ["listened for the signal. only the tune tonight, very faint.", "the beep-beep rhythm came and went.",
           "static tonight. I listened anyway, in case."]


def st(s):
    g = s.get("signals")
    if not g:
        g = s["signals"] = {"heard": [], "last": 0}
    return g


def gap_days(s):
    from . import upgrades, workshop
    return config.SIGNAL_GAP_DAYS - 4 if workshop.built(s, "radio_tower") or upgrades.has(s, "antenna") else config.SIGNAL_GAP_DAYS


def finish(robot, t, storm):
    """After watching the sky: maybe the next clue."""
    from . import mars, stars
    s = robot.s
    g = st(s)
    if t - life_clock.since(s) < config.SIGNAL_FIRST_DAY * 86400 or t - g["last"] < gap_days(s) * 86400:
        return None
    if not stars.clear_night(t, storm) or mars.earth_mars(t)["conjunction"] or robot.rng.random() >= config.SIGNAL_CHANCE:
        return None
    g["last"] = t
    n = len(g["heard"])
    text = CLUES[n] if n < len(CLUES) else robot.rng.choice(REPEATS)
    if n < len(CLUES):
        g["heard"].append({"n": n + 1, "at": t, "text": text})
    robot.store.event(t, "signal", text)
    if not robot.catching_up:
        s["thought"] = text[:160]
    return text


def public(s):
    g = st(s)
    return {"heard": [{"n": x["n"], "at": x["at"], "text": x["text"]} for x in reversed(g["heard"])],
            "listening": bool(g["heard"])}
