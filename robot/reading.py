"""Learning to read, and one short misspelled diary line a night (added 2026-12-06 at the owner's request).

His reading level (0..READ_LEVELS) follows how many different words he knows from
what visitors taught him (content words in his living lessons). It can rise at
most one step every READ_STEP_DAYS days, however much he is taught in one go, so
a flood of lessons can't turn him into a bookworm overnight. It never shows as a
number or a bar, only as words ("sounds words out").

The level changes how he writes, not what he knows:
* his notebook: each night one short line about his day, spelled the way he can
  ("tday I lernd about dogs"), getting better as his level rises;
* his thought bubble: at low levels some long words come out misspelled.
Facts, fact-check replies and chat answers are never changed.
"""
import re

from . import config, life_clock
from .textutil import content_words

WORDS = ["can't read yet, he only looks at the pictures", "knows some of his letters", "reads tiny words",
         "sounds words out, one letter at a time", "reads short sentences, slowly", "reads simple pages with a finger on the line",
         "reads most short words", "reads pretty well, if nobody rushes him", "reads long words, mostly",
         "reads nearly everything he's taught", "reads like a little bookworm robot"]
SWAPS = [("ph", "f"), ("ight", "ite"), ("ough", "uff"), ("tion", "shun"), ("ea", "ee"), ("ck", "k"), ("wh", "w"),
         ("ou", "ow"), ("ie", "ee"), ("y", "ee"), ("le", "el"), ("ed", "d"), ("ss", "s"), ("ll", "l"), ("tt", "t"),
         ("oo", "u"), ("are", "r"), ("you", "u"), ("ture", "cher"), ("ould", "ud")]
KEEP = {"bozo", "pip", "nimbus", "mars", "earth", "i", "a", "the", "and", "my"}
LINES = {
    "lesson": ["today I learned about {x}.", "somebody taught me about {x}.", "new thing today: {x}!"],
    "shelf": ["I found {x}.", "new thing on my shelf: {x}."],
    "storm": ["there was a dust storm. I was brave.", "dust storm today. I hid."],
    "neighbour": ["Nimbus came by.", "I saw Nimbus today."],
    "star": ["I named a star. it is called {x}.", "new star tonight: {x}."],
    "mail": ["a rocket brought me mail!", "I got a letter from far away."],
    "explore": ["I went exploring. {x}", "I went to look at {x}."],
    "workshop": ["I worked on my {x}.", "built more of my {x} today."],
    "market": ["it was market day.", "I went to the market and traded."],
    "beetle": ["my beetle {x} was good today.", "I fed {x}."],
    "signal": ["I heard the strange signal again.", "the radio made a funny noise. it sounded like home maybe."],
    "brave": ["I was brave today."],
    "cheer": ["someone cheered me up today."],
    "birthday": ["it was a special day!"],
    "quiet": ["nothing much happened. I looked at the sky.", "quiet day. I counted my rivets.", "I sat in the sun."],
}


def known_words(store):
    """Different words he knows from lessons he still remembers (only lessons visitors taught)."""
    seen = set()
    for m in store.memories("forgotten_at IS NULL AND hidden=0 AND superseded_by IS NULL AND kind IN ('fact','correction') "
                            "AND racked_at IS NOT NULL", limit=5000):
        seen.update(w for w in content_words(m["text"]) if len(w) > 2 and not w.isdigit())
    return len(seen)


def state(s):
    r = s.get("read")
    if not r:
        r = s["read"] = {"level": 0, "raised_at": life_clock.since(s), "words": 0}
    return r


def target(words):
    lv = 0
    for i, need in enumerate(config.READ_WORDS_FOR):
        if words >= need:
            lv = i
    return min(config.READ_LEVELS, lv)


def nightly(robot, t):
    """Once a night: count his words, maybe go up one step, and write his notebook line."""
    s = robot.s
    r = state(s)
    r["words"] = known_words(robot.store)
    if target(r["words"]) > r["level"] and t - r.get("raised_at", 0) >= config.READ_STEP_DAYS * 86400:
        r["level"] += 1
        r["raised_at"] = t
        robot.store.event(t, "reading", "I think I can read a bit better now. %s." % WORDS[r["level"]])
    line = notebook_line(robot, t)
    if line:
        nb = s.setdefault("notebook", [])
        nb.append({"at": t, "text": line, "level": r["level"]})
        del nb[:-30]
    return line


def misspell(word, rng):
    low = word.lower()
    if low in KEEP or len(low) < 4 or not low.isalpha():
        return word
    opts = [(a, b) for a, b in SWAPS if a in low]
    if opts:
        a, b = rng.choice(opts)
        low = low.replace(a, b, 1)
    elif len(low) > 4:
        i = rng.randrange(1, len(low) - 1)
        low = low[:i] + low[i + 1:]       # a letter goes missing
    return low.capitalize() if word[:1].isupper() else low


def childify(text, level, rng, strength=1.0):
    """Misspell some words, fewer the better he reads. Level 10 leaves the text alone."""
    rate = max(0.0, (config.READ_LEVELS - level) / config.READ_LEVELS) * 0.45 * strength
    if rate <= 0:
        return text
    return re.sub(r"[A-Za-z]+", lambda m: misspell(m.group(0), rng) if rng.random() < rate else m.group(0), text)


def speak(text, s, rng):
    """His thought bubble: at low levels a few words come out wrong."""
    lv = state(s)["level"]
    if lv >= 6 or rng.random() > 0.3:
        return text
    return childify(text, lv, rng, 0.35)


def notebook_line(robot, t):
    """One short line from the day's real events, in his own spelling."""
    rng = robot.rng
    evs = robot.store.events_since(t - 20 * 3600, 300)
    picks = []
    for e in evs:
        ty, tx = e["type"], e["text"]
        if ty == "lesson":
            m = re.search(r"(?:about|that) (.{3,40}?)(?:[.,!]|$)", tx)
            picks.append(("lesson", m.group(1) if m else "something new"))
        elif ty in LINES and ty != "lesson":
            x = ""
            m = re.search(r"\"([^\"]{2,30})\"", tx)
            if m:
                x = m.group(1)
            elif ty == "shelf":
                m = re.search(r"found (.{3,40}?) (?:in|on|at|from|under|after)\b", tx)
                x = m.group(1) if m else "something"
            elif ty == "explore":
                x = tx.split(".")[0][:50]
            elif ty == "workshop":
                m = re.search(r"my (\w+(?: \w+)?)", tx)
                x = m.group(1) if m else "project"
            elif ty == "beetle":
                x = (robot.s.get("beetle") or {}).get("name", "my beetle")
            picks.append((ty, x or "something"))
    key, x = rng.choice(picks) if picks else ("quiet", "")
    line = rng.choice(LINES[key]).format(x=x)
    lv = state(robot.s)["level"]
    return childify(line, lv, rng)[:100]


def public(s):
    r = state(s)
    return {"words": WORDS[r["level"]], "notebook": [{"at": x["at"], "text": x["text"]} for x in reversed(s.get("notebook") or [])][:14]}
