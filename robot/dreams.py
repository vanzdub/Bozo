"""Dreams made from his day, told the next morning (upgraded 2026-12-04 at the owner's request).

Each night he mixes two memories into a dream, draws a strange mixed picture
of it and puts it on his memory wall (as before). Now:

* the two memories come from *that day* when he can: lessons taught or racked
  today, or memories he recalled today. Only on a day with fewer than two does
  he reach back for an older one;
* a bit of the day gets in too (the weather, his neighbour, Pip, the garden,
  Tim Bolts, a gift), and the wording comes from many hand-written patterns,
  coloured by his mood (a muddled day gives a muddled dream);
* in the morning, when he wakes, he tells it: in his thought bubble, in the
  event log, to visitors who come before DREAM_TELL_UNTIL (on the page and if
  they ask in chat), and in the next diary.

Plain rules. The memory and fuel rules are unchanged: a dream memory earns no
fuel, and only reinforces the two memories it was made from.
"""
from . import config

DREAMS = [
    "I dreamed {a} and {b} were the same thing, and nobody minded.",
    "I dreamed I was putting on a show for {a}, and the whole audience was {b}.",
    "I dreamed {a} came to visit, but it was wearing {b} like a hat.",
    "I dreamed I was looking for {a} in the dunes, and every rock I turned over was {b}.",
    "I dreamed {b} was teaching {a} to sing. it was very loud.",
    "I dreamed my racks were full of {a}, and {b} was sorting them for me.",
    "I dreamed I was {a}. then I was {b}. then I was Bozo again, but taller.",
    "I dreamed {a} and {b} were dancing on Phobos.",
    "I dreamed I mailed {a} to Earth, and it came back as {b}.",
    "I dreamed I had a ticket to see {a}, but the show was about {b}.",
    "I dreamed {a} grew in my greenhouse, and its flowers were {b}.",
    "I dreamed a long train of {a} rolled past the warehouse, with {b} driving.",
]
EXTRAS = {
    "neighbour": ["{n} was there too, measuring everything.", "{n} kept saying it was \"statistically unlikely\".",
                  "{n} held up a sign that said \"told you so\"."],
    "pip": ["Pip flew loops around it all.", "Pip was the size of a bus.", "Pip was narrating, in beeps."],
    "frost": ["and the ground was all frost and sparkles.", "everything was covered in frost, and it crunched."],
    "fog": ["it was so foggy I could only hear it.", "it all happened inside a big soft cloud of fog."],
    "storm": ["the dust was so thick it was like swimming.", "a dust storm kept trying to blow it all away."],
    "sunset": ["the sky was blue, like a Mars sunset.", "it was sunset the whole time, the blue kind."],
    "garden": ["my plants were watching. the {p} clapped.", "the {p} from my greenhouse was there, much bigger."],
    "cafe": ["afterwards we all got double-doubles at Tim Bolts.", "the Tim Bolts speaker kept saying \"have a bolty day\"."],
    "gift": ["and my {g} was in it, shining.", "I was holding my {g} the whole time."],
}
MOOD_ENDS = {
    "muddled": ["I woke up more confused than before.", "I'm still not sure which part was real."],
    "lonely": ["I woke up and wished somebody had been there to see it.", "it felt like having company."],
    "proud": ["I think it was a good dream. I learned something in it.", "I woke up smiling. on the inside."],
    "wistful": ["I woke up missing something.", "Earth was in it somewhere, I think."],
}
NIGHTMARE = ["I dreamed I couldn't find {a} anywhere, and my racks were empty.",
             "I dreamed {a} kept turning into {b} every time I tried to draw it."]
TELL = ["good morning! I had the strangest dream. {d}", "I had a dream last night. {d}",
        "you won't believe what I dreamed. {d}", "listen to this. {d}"]


def day_memories(robot, t):
    """Two memories for tonight's dream: today's first, older ones only to fill in."""
    since = t - config.DREAM_DAY_HOURS * 3600
    base = ("forgotten_at IS NULL AND hidden=0 AND racked_at IS NOT NULL AND kind NOT IN ('dream','puzzle') "
            "AND superseded_by IS NULL")
    today = robot.store.memories(base + " AND (created_at > ? OR last_recalled_at > ?)", (since, since),
                                 order="RANDOM()", limit=2)
    if len(today) >= 2:
        return today, True
    have = {m["id"] for m in today}
    rest = [m for m in robot.store.memories(base, order="RANDOM()", limit=4) if m["id"] not in have]
    return (today + rest)[:2], False


def ingredients(robot, t):
    """Bits of his real day that might slip into the dream."""
    from . import weather
    s = robot.s
    out = []
    n = s.get("neighbour") or {}
    if n.get("met") and t - n.get("last_seen", 0) < 30 * 3600:
        out.append(("neighbour", {"n": n["name"]}))
    v = weather.today(t)
    if robot.storm_strength(t):
        out.append(("storm", {}))
    elif v.get("frost"):
        out.append(("frost", {}))
    elif v.get("fog"):
        out.append(("fog", {}))
    elif v.get("sky") in ("clear", "hazy"):
        out.append(("sunset", {}))
    g = s.get("garden") or {}
    ps = [p for p in g.get("pots") or [] if p and p["growth"] >= 8]
    if ps:
        from .garden import PLANTS
        out.append(("garden", {"p": PLANTS[robot.rng.choice(ps)["kind"]][0]}))
    if t - s.get("cafe_last_at", 0) < 30 * 3600:
        out.append(("cafe", {}))
    if s.get("pet"):
        out.append(("pip", {}))
    gifts = s.get("belongings") or []
    if gifts:
        out.append(("gift", {"g": robot.rng.choice(gifts)["text"].replace("a ", "", 1).replace("an ", "", 1)}))
    return out


def compose(robot, t, a, b, mood):
    rng = robot.rng
    if mood == "muddled" and rng.random() < 0.5:
        text = rng.choice(NIGHTMARE)
    else:
        last = (robot.s.get("dream_last") or {}).get("pattern")
        choices = [d for d in DREAMS if d != last] or DREAMS
        text = rng.choice(choices)
    pattern = text
    text = text.format(a=a, b=b)
    bits = ingredients(robot, t)
    if bits:
        key, kw = rng.choice(bits)
        text += " " + rng.choice(EXTRAS[key]).format(**kw)
    if mood in MOOD_ENDS and rng.random() < 0.6:
        text += " " + rng.choice(MOOD_ENDS[mood])
    return text[:240], pattern


def remember(robot, t, mid, text, pattern, from_today):
    s = robot.s
    s["dream_last"] = {"id": mid, "text": text, "at": t, "told": False, "pattern": pattern, "today": from_today}
    journal = s.setdefault("dream_journal", [])
    journal.append({"id": mid, "text": text, "at": t})
    del journal[:-config.DREAMS_KEEP]


def morning(robot, t):
    """Just woke up: tell last night's dream (once)."""
    s = robot.s
    d = s.get("dream_last")
    if not d or d.get("told") or t - d["at"] > 16 * 3600:
        return None
    d["told"] = True
    s["dreams_told"] = s.get("dreams_told", 0) + 1
    line = robot.rng.choice(TELL).format(d=d["text"])
    robot.store.event(t, "dream", "told my dream: " + d["text"])
    if not robot.catching_up:
        s["thought"] = line[:160]
    return line


def tell_line(s, t):
    """For visitors this morning: the dream, or '' (only until DREAM_TELL_UNTIL, the day after)."""
    from .engine import hour
    d = s.get("dream_last")
    if not d or t - d["at"] > 18 * 3600 or not d.get("told") or hour(t) >= config.DREAM_TELL_UNTIL:
        return ""
    return "I had a dream last night. " + d["text"]


def last_text(s, t, within_hours=48):
    d = s.get("dream_last")
    if not d or t - d["at"] > within_hours * 3600:
        return ""
    return d["text"]


def public(s):
    return [{"at": j["at"], "text": j["text"]} for j in reversed(s.get("dream_journal") or [])][:7]
