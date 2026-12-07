"""His own inventions: things he dreams up from what he knows and builds at the Rusty Hammer
(added 2026-12-07 at the owner's request: "start with basic projects, and as he keeps making
things and exploring Wikipedia, his knowledge slowly grows into bigger, better creations").

Plain rules, no model, no key:

* **Ideas come from what he really knows.** Each invention is about one to three things
  from his checked lessons (confirmed or partly true, still remembered) and the pages he
  read himself on Wikipedia. It says where the idea came from ("Sam taught me about
  volcanoes", "I read about Steam locomotive"). Opinions, unchecked hearsay and things
  that look like real people are never used.
* **What he can make grows slowly.** Seven kinds, from little scrap models to a simulator
  (KINDS). He moves up one kind only when all of these hold: he knows enough different
  checked things, he has read enough pages, he has made at least INV_PRACTICE things of
  the kind he makes now, and INV_LEVEL_GAP_DAYS have passed since the last step. With lots
  of teaching that is about a step every two or three weeks; with little teaching he stays
  on toys for a long time. He can never skip a kind and nobody can speed it up.
* **He shares the bench.** Inventions are built with the same `workshop` action and the
  same daily minutes as the seven fixed projects, taking turns with them, so the fixed
  ones are not slowed much and nothing gets built faster than before.
* **Not every one works.** Early tries are often wobbly or don't work at all; practice at
  a kind makes the next one more likely to work. A flop still counts as practice.
* Never fuel, memories, verdicts or progress toward home. Topic text is checked text
  (lesson topics and Wikipedia titles), filtered again and shown escaped.
"""
import hashlib
import re

from . import config, life_clock, safety
from .textutil import clean_text

# level: key, what he calls the kind, plural, minutes of work, scrap, ingredients, name patterns
KINDS = [
    ("model", "a little scrap model", "little scrap models", 80, 1, 1,
     ["a little scrap {a}", "a tiny model {a} made of bolts", "a {a} out of bent wire"]),
    ("toy", "a toy that moves", "toys that move", 150, 2, 1,
     ["a wind-up {a}", "a {a} on wheels", "a {a} that wobbles when you poke it", "a spring-loaded {a}"]),
    ("gadget", "a gadget", "gadgets", 240, 3, 2,
     ["a {a} detector (it looks for {b})", "a {b}-powered {a} gadget", "a {a}-and-{b} gadget with a button"]),
    ("machine", "a machine", "machines", 380, 4, 2,
     ["a {a} machine with {b} parts", "a machine that sorts {a} from {b}", "a {a}-{b} engine that goes round and round"]),
    ("program", "a program on the old terminal", "little programs", 480, 0, 2,
     ["a tiny {a} game where you dodge {b}", "a program that counts {a} and {b}", "a {a} quiz game with {b} questions"]),
    ("big_model", "a big working model", "big working models", 760, 6, 3,
     ["a big working model of {a}, with {b} and {c}", "a model {a} town with {b} and {c} in it"]),
    ("simulator", "a simulator", "simulators", 1100, 8, 3,
     ["a {a} simulator, with {b} and {c}", "a {a} simulator you can sit in (it has {b} and {c})"]),
]
# what he must know before he tries the next kind: (different checked things, pages read, reading level)
NEEDS = [None, (4, 10, 0), (10, 30, 1), (18, 70, 2), (28, 120, 3), (42, 200, 4), (60, 300, 5)]
OUTCOMES = {
    "works": ["it works! I made {n}, and it works!", "{n}: done, and it actually works. Hammy clapped. sort of.",
              "finished {n}. it works first time. I'm amazed too."],
    "wobbly": ["finished {n}. it sort of works. it wobbles a lot.", "{n} is done. it works if you hold it still.",
               "I made {n}. half of it works. that's a start."],
    "flop": ["{n} doesn't work. at all. but now I know why, I think.", "I tried to make {n}. it fell apart. next time!",
             "{n} made a funny noise and stopped. I learned a lot though."],
}
STEP_UP = {
    "toy": "I think I can make things that move now!",
    "gadget": "I know enough things now to put two ideas together. gadgets!",
    "machine": "I want to try a real machine. with lots of parts.",
    "program": "I'm going to try writing a program on the old terminal in the workshop.",
    "big_model": "I'm ready for something big. a whole working model.",
    "simulator": "I want to build a simulator. like a real one. it will take ages.",
}
THOUGHTS = ["working on my own idea: {n}.", "{n}. it was my idea!", "I hope {n} works this time.",
            "Hammy doesn't understand {n}. that's fine. I barely do.", "drawing the plan for {n} again. it changed."]
KEEP = 40                 # finished inventions kept in his state (older ones are only counted)
_PERSON = re.compile(r"\b(born|died|singer|actor|actress|rapper|politician|president|footballer|player|writer|"
                     r"author|painter|composer|musician|king|queen|prince|princess|saint|pope|scientist|"
                     r"physicist|chemist|inventor|businessman|entrepreneur|director|presenter|youtuber)\b", re.I)
_YEARS = re.compile(r"\(\s*(born\s+)?\d{3,4}\s*[-–]")


def st(s):
    v = s.get("inv")
    if not v:
        v = s["inv"] = {"level": 0, "raised_at": None, "made": [], "n": 0, "at_level": 0, "current": None,
                        "know": {"topics": 0, "pages": 0, "read": 0, "at": 0}, "turn": "fixed"}
    return v


def kind(s):
    return KINDS[st(s)["level"]]


# ---------------------------------------------------------------- what he knows

def _checked(store, limit=400):
    return store.memories("forgotten_at IS NULL AND hidden=0 AND superseded_by IS NULL AND kind IN ('fact','correction') "
                          "AND verdict IN ('confirmed','partly') AND length(topic) BETWEEN 2 AND 30",
                          order="last_recalled_at DESC", limit=limit)


def measure(robot, t):
    """How much he knows, worked out at night (a few small queries) and kept for the day."""
    from . import reading
    s = robot.s
    v = st(s)
    topics = robot.store.one("SELECT COUNT(DISTINCT topic) AS n FROM memories WHERE forgotten_at IS NULL AND hidden=0 "
                             "AND superseded_by IS NULL AND kind IN ('fact','correction') AND verdict IN ('confirmed','partly')")
    pages = robot.store.one("SELECT COUNT(DISTINCT title) AS n FROM readings")
    v["know"] = {"topics": int((topics or {}).get("n") or 0), "pages": int((pages or {}).get("n") or 0),
                 "read": reading.state(s)["level"], "at": t}
    return v["know"]


def ready_for_next(v):
    """True when what he knows and his practice allow the next kind (time is checked separately)."""
    lv = v["level"]
    if lv + 1 >= len(KINDS):
        return False
    topics, pages, read = NEEDS[lv + 1]
    k = v["know"]
    return (v["at_level"] >= config.INV_PRACTICE and k["topics"] >= topics and k["pages"] >= pages
            and k["read"] >= read)


def nightly(robot, t):
    s = robot.s
    v = st(s)
    if v["raised_at"] is None:
        v["raised_at"] = max(life_clock.since(s), t - config.INV_LEVEL_GAP_DAYS * 86400 // 2)
    measure(robot, t)
    if ready_for_next(v) and t - v["raised_at"] >= config.INV_LEVEL_GAP_DAYS * 86400:
        v["level"] += 1
        v["at_level"] = 0
        v["raised_at"] = t
        k = KINDS[v["level"]]
        robot.store.event(t, "invent", STEP_UP.get(k[0], "I think I can make bigger things now."))


# ---------------------------------------------------------------- ideas

def _personish(text):
    return bool(_PERSON.search(text or "") or _YEARS.search(text or ""))


def _ok(name):
    name = clean_text(name, 40).strip(" .,:;!?\"'")
    if len(name) < 2 or not any(c.isalpha() for c in name):
        return ""
    if safety.check_research_text(name) != name:
        return ""
    return name


def _display(title):
    """Wikipedia titles keep proper nouns; a plain noun like "Steam locomotive" reads better lower-case."""
    w = title.split()
    if len(w) > 1 and w[1][:1].islower():
        return title[:1].lower() + title[1:]
    if len(w) == 1 and len(title) > 1 and title[1:].islower():
        return title.lower()
    return title


def ingredients(robot, n):
    """n different things he knows, each with why he knows it. Taught things first."""
    rng = robot.rng
    out, seen = [], set()
    mems = [m for m in _checked(robot.store, 200) if not _personish(m.get("text"))]
    mems = mems[:60]
    rng.shuffle(mems)
    reads = robot.store.readings("1=1", (), limit=80)
    reads = [r for r in reads if not _personish((r.get("description") or "") + " " + (r.get("extract") or "")[:160])]
    rng.shuffle(reads)
    # mostly taught things; his own reading fills in (and is the main source for programs)
    pools = [("m", m) for m in mems] + [("r", r) for r in reads]
    if reads and rng.random() < 0.35:
        pools = [("r", r) for r in reads[:3]] + pools
    for src, x in pools:
        if len(out) >= n:
            break
        if src == "m":
            name = _ok(x["topic"])
            who = (x.get("teacher_name") or "").strip()
            why = "%s taught me about %s" % (who, name) if who else "someone taught me about %s" % name
            ref = {"kind": "lesson", "id": x["id"]}
        else:
            name = _ok(_display(x.get("title") or ""))
            why = "I read about %s on Wikipedia" % name
            ref = {"kind": "page", "id": x["id"]}
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        out.append({"name": name, "why": why, "ref": ref})
    return out


def _seed(text):
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:8], 16)


def new_idea(robot, t):
    """Dream up the next invention of the kind he makes now. None if he doesn't know enough yet."""
    v = st(robot.s)
    k = KINDS[v["level"]]
    got = ingredients(robot, k[5])
    if len(got) < k[5]:
        return None
    pattern = robot.rng.choice(k[6])
    name = pattern.format(**{c: g["name"] for c, g in zip("abc", got)})
    return {"name": name, "kind": k[0], "level": v["level"], "need": k[3], "scrap": k[4], "done": 0, "since": t,
            "from": [{"name": g["name"], "why": g["why"]} for g in got], "seed": _seed(name + str(t))}


# ---------------------------------------------------------------- at the bench (called by workshop.py)

def can_start(robot_or_s, w):
    v = st(robot_or_s)
    if v["current"]:
        return True
    return w["scrap"] >= KINDS[v["level"]][4] and v["know"]["topics"] + v["know"]["pages"] >= 1


def start(robot, t, w):
    """Start an invention: pay the scrap and fix the idea. False when he has no idea he can make yet."""
    v = st(robot.s)
    if v["current"]:
        return True
    idea = new_idea(robot, t)
    if not idea or w["scrap"] < idea["scrap"]:
        return False
    w["scrap"] -= idea["scrap"]
    v["current"] = idea
    robot.store.event(t, "invent", "I had an idea: %s! (%s.) I'm going to build it." % (idea["name"], idea["from"][0]["why"]))
    if not robot.catching_up:
        robot.s["thought"] = "new idea: %s. it might not work." % idea["name"]
    return True


def work(v_s, n):
    v = st(v_s)
    if v["current"]:
        v["current"]["done"] += n


def finish(robot, t):
    s = robot.s
    v = st(s)
    cur = v["current"]
    if not cur or cur["done"] < cur["need"]:
        return None
    # practice at this kind makes it more likely to work; a bigger kind is harder at first
    p_work = min(0.85, 0.35 + 0.12 * v["at_level"] - 0.02 * cur["level"])
    p_flop = max(0.05, 0.3 - 0.06 * v["at_level"])
    r = robot.rng.random()
    out = "works" if r < p_work else "flop" if r > 1 - p_flop else "wobbly"
    days = max(1, round((t - cur["since"]) / 86400))
    done = {"name": cur["name"], "kind": cur["kind"], "level": cur["level"], "from": cur["from"], "seed": cur["seed"],
            "outcome": out, "at": t, "days": days}
    v["made"] = (v["made"] + [done])[-KEEP:]
    v["n"] += 1
    v["at_level"] += 1
    v["current"] = None
    robot.store.event(t, "invent", robot.rng.choice(OUTCOMES[out]).format(n=cur["name"]) +
                      " (%d day%s of work.)" % (days, "" if days == 1 else "s"))
    s["curiosity"] = max(0.0, s["curiosity"] - (6 if out == "works" else 3))
    s["loneliness"] = max(0.0, s["loneliness"] - (5 if out == "works" else 2))
    if not robot.catching_up:
        s["thought"] = robot.rng.choice(OUTCOMES[out]).format(n=cur["name"])
    return out


def thought(robot):
    cur = st(robot.s)["current"]
    return robot.rng.choice(THOUGHTS).format(n=cur["name"]) if cur else None


# ---------------------------------------------------------------- the page

def _hint(v):
    """Where he is, in words only (no numbers or bars)."""
    lv = v["level"]
    if lv + 1 >= len(KINDS):
        return "he makes the biggest things he knows how to. he keeps getting better at them."
    nxt = KINDS[lv + 1][2]
    topics, pages, read = NEEDS[lv + 1]
    k = v["know"]
    missing = []
    if v["at_level"] < config.INV_PRACTICE:
        missing.append("more practice")
    if k["topics"] < topics:
        missing.append("to be taught more things")
    if k["pages"] < pages:
        missing.append("to read more on his own")
    if k["read"] < read:
        missing.append("to read better")
    if not missing:
        return "he's nearly ready to try %s. it takes time." % nxt
    return "before he tries %s he needs %s." % (nxt, " and ".join(missing) if len(missing) < 3
                                               else ", ".join(missing[:-1]) + " and " + missing[-1])


def how_far(done, need):
    from .workshop import how_far as hf
    return hf(done, need)


def public(s):
    v = st(s)
    cur = v["current"]
    return {"kind": KINDS[v["level"]][2], "level": v["level"], "kinds": [k[2] for k in KINDS],
            "hint": _hint(v), "made_count": v["n"],
            "current": {"name": cur["name"], "kind": cur["kind"], "level": cur["level"], "from": cur["from"],
                        "seed": cur["seed"], "how_far": how_far(cur["done"], cur["need"]),
                        "progress": round(min(1.0, cur["done"] / float(cur["need"])), 2)} if cur else None,
            "made": [{"name": m["name"], "kind": m["kind"], "level": m["level"], "from": m["from"], "seed": m["seed"],
                      "outcome": m["outcome"], "at": m["at"], "days": m["days"]} for m in reversed(v["made"][-12:])]}
