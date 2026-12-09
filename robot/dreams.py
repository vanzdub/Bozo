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

Fixed 2026-12-09 (the owner: "his dreams don't make sense"): a dream is only
about things he can picture, said as words ("a bee", "dogs", never "reduced"
or "bee bee"), about two different things, with one detail he really knows
about one of them ("the dog barked the whole time", because his lesson says
dogs bark), and its picture shows those two things, not a jumble.

Plain rules. The memory and fuel rules are unchanged: a dream memory earns no
fuel, and only reinforces the two memories it was made from.
"""
import re

from . import config, drawing

# {a}/{b}: "a bee" or a name; {as_}/{bs}: "bees"; {the_a}: "the bee". Only things he can picture go in.
DREAMS = [
    "I dreamed {a} and {b} were the same thing, and nobody minded.",
    "I dreamed I was putting on a show for {a}, and the whole audience was {bs}.",
    "I dreamed {a} came to visit, wearing {b} like a hat.",
    "I dreamed I was looking for {a} in the dunes, and under every rock there were {bs}.",
    "I dreamed {b} was teaching {a} to sing. it was very loud.",
    "I dreamed my racks were full of {as_}, and {b} was sorting them for me.",
    "I dreamed I was {a}. then I was {b}. then I was Bozo again, but taller.",
    "I dreamed {a} and {b} were dancing on Phobos.",
    "I dreamed I mailed {a} to Earth, and it came back as {b}.",
    "I dreamed I had a ticket to see {a}, but the show was all about {bs}.",
    "I dreamed {a} grew in my greenhouse, and its flowers were tiny {bs}.",
    "I dreamed a long train of {as_} rolled past the warehouse, with {b} driving.",
]
# which slot of a pattern is "many" (drawn as a little crowd)
MANY = {"bs": "b", "as_": "a"}
# a detail he really knows: when a memory's own words say it, the dream shows it
DOES = [
    (r"\bbark", "barked the whole time"),
    (r"\bhoney\b", "made honey out of nothing"),
    (r"\b(pollen|polene|nectar)\b", "left pollen on everything"),
    (r"\bshells?\b", "kept hiding in a shell"),
    (r"\beggs?\b", "laid an egg, very carefully"),
    (r"\b(fly|flies|flying|flew)\b", "flew loops over everything"),
    (r"\b(swim|swims|swimming)\b|\bin and out of water\b", "swam through the air like it was water"),
    (r"\b(sing|sings|singer|song|songs|musician|music)\b", "sang the whole time"),
    (r"\b(dance|dances|dancer|dancing)\b", "danced"),
    (r"\b(roots?|trunk|branch|branches)\b", "put roots down into the warehouse floor"),
    (r"\b(leaf|leaves)\b", "dropped leaves on my head"),
    (r"\b(droplets?|rain|ice crystals?)\b", "rained a little, on purpose"),
    (r"\bbite\b", "tried to bite my tread"),
    (r"\b(meow|purr)", "purred like a motor"),
    (r"\b(roar)", "roared, but politely"),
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
NIGHTMARE = ["I dreamed I couldn't find {the_a} anywhere, and my racks were empty.",
             "I dreamed {the_a} kept turning into {b} every time I tried to draw it."]
TELL = ["good morning! I had the strangest dream. {d}", "I had a dream last night. {d}",
        "you won't believe what I dreamed. {d}", "listen to this. {d}"]


# ideas, not things: they can't sit in an audience or drive a train
NOT_THINGS = {"sleep", "nap", "dream", "chemistry", "physics", "science", "math", "biology", "medicine", "history",
              "electricity", "energy", "heat", "light", "time", "love", "art", "music", "weather", "space", "day",
              "night", "summer", "winter", "year", "century", "hour", "minute", "olympic", "family", "language", "word"}


def _plural(w):
    if w in ("sheep", "fish", "deer"):
        return w
    if w in ("mouse",):
        return "mice"
    if w in ("person",):
        return "people"
    if re.search(r"[^aeiou]y$", w):
        return w[:-1] + "ies"
    if re.search(r"(s|sh|ch|x|z)$", w):
        return w + "es"
    return w + "s"


def thing(m):
    """What a memory looks like in a dream: {"word", "name", "draw", "does"}, or None.

    Only memories about something he can picture: a thing from his drawing
    table ("a bee", "a tree") or a named person ("Michael Jackson"). Words like
    "reduced" or "mass" and a hello don't go into dreams.
    """
    from .classify import _NAME, strip_label
    text = strip_label(m.get("text") or "")
    low = text.lower()
    does = next((d for pat, d in DOES if re.search(pat, low)), "")
    if drawing._person(text, m.get("facts") or []):
        n = _NAME.search(text)
        if n and n.start() < 3:
            return {"word": n.group(1), "name": True, "draw": None, "does": does}
    head = re.findall(r"[a-z]+", low)[:6]          # it has to be what the memory is about, near the start
    for word, shape, _c, _n, _s in drawing._things(text, []):
        if not word or word in drawing.GENERIC or word in NOT_THINGS:
            continue
        raw = next((r for r in head if drawing._find(drawing.SHAPES, r) == word), None)
        if not raw or raw in NOT_THINGS:
            continue
        for cut, add in (("ies", "y"), ("es", ""), ("s", "")):
            if raw.endswith(cut) and not raw.endswith("ss") and drawing._find(drawing.SHAPES, raw[:-len(cut)] + add) == word:
                raw = raw[:-len(cut)] + add
                break
        return {"word": raw, "name": False, "draw": word, "does": does}
    return None


def forms(th):
    """The ways a dream sentence can say it."""
    w = th["word"]
    if th["name"]:
        return {"one": w, "the": w, "many": "lots of little " + w + "s"}
    art = "an" if w[:1] in "aeiou" else "a"
    return {"one": art + " " + w, "the": "the " + w, "many": _plural(w)}


def day_memories(robot, t):
    """Two memories for tonight's dream, about two different things he can picture: today's first."""
    since = t - config.DREAM_DAY_HOURS * 3600
    base = ("forgotten_at IS NULL AND hidden=0 AND racked_at IS NOT NULL AND kind NOT IN ('dream','puzzle') "
            "AND superseded_by IS NULL")
    today = robot.store.memories(base + " AND (created_at > ? OR last_recalled_at > ?)", (since, since),
                                 order="RANDOM()", limit=12)
    picked, words = [], set()
    def take(rows):
        for m in rows:
            th = thing(m)
            if len(picked) < 2 and th and th["word"].lower() not in words and m["id"] not in {p["id"] for p in picked}:
                words.add(th["word"].lower())
                picked.append(m)
    take(today)
    if len(picked) >= 2:
        return picked, True
    take(robot.store.memories(base, order="RANDOM()", limit=30))
    return picked, False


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
    """a, b: things from thing(). Returns (text, pattern, which slot is a crowd or "")."""
    rng = robot.rng
    if mood == "muddled" and rng.random() < 0.5:
        text = rng.choice(NIGHTMARE)
    else:
        last = (robot.s.get("dream_last") or {}).get("pattern")
        choices = [d for d in DREAMS if d != last] or DREAMS
        text = rng.choice(choices)
    pattern = text
    fa, fb = forms(a), forms(b)
    many = next((slot for key, slot in MANY.items() if "{" + key + "}" in pattern), "")
    text = text.format(a=fa["one"], b=fb["one"], as_=fa["many"], bs=fb["many"], the_a=fa["the"])
    parts = [text]
    # one thing he really knows about one of them shows up in the dream
    for th, f, slot in ((a, fa, "a"), (b, fb, "b")):
        if th.get("does"):
            who = f["many"] if many == slot and not th["name"] else f["the"]
            parts.append(who + " " + th["does"] + ".")
            break
    bits = ingredients(robot, t)
    if bits:
        key, kw = rng.choice(bits)
        parts.append(rng.choice(EXTRAS[key]).format(**kw))
    if mood in MOOD_ENDS and rng.random() < 0.6:
        parts.append(rng.choice(MOOD_ENDS[mood]))
    out = parts[0]
    for p in parts[1:]:
        if len(out) + 1 + len(p) <= 240:
            out += " " + p
    return out, pattern, many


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
