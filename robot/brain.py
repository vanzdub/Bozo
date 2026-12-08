"""His brain engine (added 2026-12-08 at the owner's request: "can we give Bozo a brain engine").

Until now his parts worked side by side: needs, moods, memories, beliefs, habits.
This module joins them up with three plain-rule pieces, so he seems to *think*:

* what's on his mind: a few things he is thinking about right now (a lesson that
  just came in, a memory he recalled, someone who came by, a worry about his
  battery or a storm). They fade over hours unless something brings them back.
  The topic of his thought bubble comes from here first;
* a web of memories: when a memory goes on his racks it gets linked to the ones
  most like it (shared words, the same kind of thing) or, failing that, to what he
  learned just before it ("I learned them on the same day"). Dreams link the two
  memories they mixed. A link he uses gets stronger; one he never uses fades
  (slowly: about two months to halve). Pondering follows these links, so one memory
  reminds him of another ("the moon... that reminds me of cheese"). He only links
  things he already knows: nothing new is ever learned here;
* learning from experience: after each thing he does he checks whether it made
  his loneliness, curiosity or muddle better or worse, compared with his other
  choices. Over weeks (small steps, many tries) he learns what helps, leans
  toward it a little when that feeling is strong, and sometimes says so ("I've
  noticed watching the sky helps when I'm lonely").

Slow on purpose (the owner's rule): learning starts after a week, needs many tries
per thing, and he says at most one new thing he learned every few days. Plain
rules, no model. It never changes fuel, verdicts or hidden progress. The only
memory change is the normal recall boost pondering always gave, now aimed along a
link instead of at a random memory.
"""
import re

from . import config, drawing
from .textutil import content_words

FEELINGS = ("loneliness", "curiosity", "confusion")
WHEN = {"loneliness": "when I'm lonely", "curiosity": "when I'm itching to know things",
        "confusion": "when my head is muddled"}
FEELING_WORD = {"loneliness": "lonely", "curiosity": "curious", "confusion": "muddled"}
ING = {
    "sort_racks": "sorting my racks", "draw": "drawing", "research": "looking things up", "ponder": "thinking things over",
    "wander": "wandering in the dunes", "watch_sky": "watching the sky for Earth", "tinker": "tinkering",
    "browse": "reading on my computer", "cafe": "a coffee at Tim Bolts", "garden": "looking after my plants",
    "visit": "visiting Nimbus", "repair_shop": "a service at the Fix-It Booth", "explore": "exploring",
    "workshop": "building things at the workshop", "market": "going to the market",
}
# what he learns nothing from: the clock, the sun and visitors drive these, not choice
NOT_LEARNED = ("sleep", "recharge", "shelter")
GROUP_WORDS = {
    "animal": "they're both animals", "bird": "they're both birds", "fish": "they both live in water",
    "wave": "they both have water in them", "planet": "they're both planets", "star": "they're both up in the sky",
    "sun": "they're both bright", "moon": "they're both up in the sky", "tree": "they both grow",
    "flower": "they both grow", "fruit": "you can eat them both", "bowl": "you can eat them both",
    "note": "they're both music", "guitar": "they're both music", "piano": "they're both music",
    "drum": "they're both music", "book": "they both have words", "person": "they're both about people",
    "house": "they're both places", "tower": "they're both tall", "mountain": "they're both big and tall",
    "car": "they both go places", "rocket": "they both go places", "boat": "they both go places",
    "gear": "they're both machines", "screen": "they both have screens", "bolt": "they both have sparks",
    "flame": "they're both hot", "atom": "they're both science", "digits": "they both have numbers",
    "clock": "they're both about time", "coin": "they're both shiny", "bug": "they're both bugs",
    "cloud": "they're both weather", "rain": "they're both weather", "snow": "they're both cold",
    "flag": "they're both countries", "crown": "they both have crowns", "heart": "they both have love in them",
    "ball": "they're both games", "brush": "they're both art", "robot": "they're both robots",
    "dune": "they're both sandy",
}
WORRIES = {
    "battery": ("my battery", lambda s: 100 - s["battery"] if s["battery"] < 25 else 0),
    "loneliness": ("being on my own", lambda s: s["loneliness"] if s["loneliness"] > 70 else 0),
    "confusion": ("the muddle in my head", lambda s: s["confusion"] if s["confusion"] > 65 else 0),
    "curiosity": ("all the things I don't know", lambda s: s["curiosity"] if s["curiosity"] > 80 else 0),
}


def st(s):
    b = s.get("brain")
    if not b:
        b = s["brain"] = {"since": 0, "mind": [], "links": {}, "chain": [], "learn": {}, "insights": [],
                          "last_insight": 0, "start": None, "linked_at": 0, "ponder": None, "last_chain_event": 0, "v": 2}
    return b


def started(s, t):
    """A new Bozo starts at birth; one already running starts thinking this way today (slow growth)."""
    b = st(s)
    if not b["since"]:
        born = s.get("born_at") or t
        b["since"] = born if born >= t - 3600 else t     # (old memories still get linked, a few at a time)
    return b["since"]


def days(s, t):
    return (t - started(s, t)) / 86400.0


def _key(a, b):
    a, b = sorted((int(a), int(b)))
    return "%d-%d" % (a, b)


def _ends(k):
    a, b = k.split("-")
    return int(a), int(b)


# ------------------------------------------------------------------ what's on his mind
def think_of(s, t, key, what, kind, mid=None, w=1.0):
    """Put something on his mind (or bring it back to the front)."""
    b = st(s)
    _fade_mind(b, t)
    for it in b["mind"]:
        if it["key"] == key:
            it["w"] = min(1.0, max(it["w"], w) + 0.15)
            it["at"], it["what"] = t, what
            break
    else:
        b["mind"].append({"key": key, "what": what[:60], "kind": kind, "mid": mid, "w": w, "at": t})
    b["mind"].sort(key=lambda it: -it["w"])
    del b["mind"][config.BRAIN_MIND_MAX:]


def _fade_mind(b, t):
    keep = []
    for it in b["mind"]:
        dt = max(0.0, t - it.get("faded_at", it["at"]))
        it["w"] *= 0.5 ** (dt / (config.BRAIN_MIND_HALF_HOURS * 3600))
        it["faded_at"] = t
        if it["w"] >= 0.1:
            keep.append(it)
    b["mind"] = keep


def focus(s):
    """The memory at the front of his mind, if any."""
    for it in st(s)["mind"]:
        if it["kind"] == "memory" and it.get("mid"):
            return it
    return None


def topic(robot):
    """A topic for his thought bubble: usually the memory on his mind."""
    f = focus(robot.s)
    if f and robot.rng.random() < config.BRAIN_TOPIC_FROM_MIND:
        return f["what"]
    return None


def step(robot, t, minutes):
    """Every half hour or so: worries come and go, new memories get linked."""
    s = robot.s
    b = st(s)
    started(s, t)
    if s["minutes"] % 30 and minutes < 10:
        return
    _fade_mind(b, t)
    if b.get("v", 1) < 2:
        recheck(robot)
    for k, (what, how) in WORRIES.items():
        v = how(s)
        if v:
            think_of(s, t, "worry:" + k, what, "worry", w=min(1.0, v / 100 + 0.2))
    if robot.storm_strength(t) > 0.25:
        think_of(s, t, "storm", "the dust storm", "worry", w=0.8)
    q = (s.get("question") or {}).get("text")
    if q:
        think_of(s, t, "question", q, "question", w=0.4)
    link_new(robot, t)


def lesson_arrived(robot, mid, topic_, t):
    think_of(robot.s, t, "mem:%d" % mid, topic_ or "a new lesson", "memory", mid=mid, w=1.0)


def visitor(robot, t):
    think_of(robot.s, t, "visitor", "someone who came by", "visitor", w=0.9)


# ------------------------------------------------------------------ the web of memories
_NOT = re.compile(r"\b(?:not|no|never|isn't|aren't|wasn't|nor)\s+(?:a\s+|an\s+|the\s+)?([a-z]+)", re.I)


def _features(m):
    text = "%s %s" % (m.get("topic") or "", (m.get("text") or "")[:200])
    denied = set(content_words(" ".join(_NOT.findall(text))))    # "a turtle is not a mammal": not about mammals
    words = set(w for w in content_words(_NOT.sub(" ", text)) if len(w) > 2) - denied
    groups = set()
    for w in words:
        g = drawing.SHAPES.get(w)
        if g:
            groups.add(g)
    return words, groups


def _why(wa, ga, wb, gb):
    shared = sorted(wa & wb, key=len, reverse=True)
    if shared:
        return "they both have “%s” in them" % shared[0], 1.0 + 0.5 * (len(shared) - 1)
    g = sorted(ga & gb)
    if g:
        return GROUP_WORDS.get(g[0], "they're the same kind of thing"), 0.8
    return "", 0.0


def _active(robot):
    return robot.store.memories("forgotten_at IS NULL AND hidden=0 AND kind NOT IN ('puzzle','dream') "
                                "AND superseded_by IS NULL AND racked_at IS NOT NULL", order="id DESC",
                                limit=config.BRAIN_LINK_SCAN)


def link_new(robot, t):
    """Link memories that went on his racks since last time to the ones most like them."""
    b = st(robot.s)
    at, last = b["linked_at"], b.get("linked_id", 0)      # where he got to: (racked time, id)
    rows = robot.store.memories("(racked_at > ? OR (racked_at = ? AND id > ?)) AND forgotten_at IS NULL AND hidden=0 "
                                "AND kind NOT IN ('puzzle','dream') AND superseded_by IS NULL", (at, at, last),
                                order="racked_at ASC, id ASC", limit=config.BRAIN_LINK_BATCH)
    if not rows:
        return 0
    others = _active(robot)
    feats = {o["id"]: _features(o) for o in others}
    made = 0
    for m in rows:
        wa, ga = feats.get(m["id"]) or _features(m)
        cands = []
        for o in others:
            if o["id"] == m["id"]:
                continue
            why, score = _why(wa, ga, *feats[o["id"]])
            if score:
                cands.append((score, -abs(o["id"] - m["id"]), o, why))
        cands.sort(key=lambda c: (c[0], c[1]), reverse=True)
        picked = cands[:config.BRAIN_LINKS_PER_NEW]
        if not picked:     # nothing alike: what he learned just before it, if it was the same day
            prev = [o for o in others if o["id"] < m["id"] and abs((o.get("created_at") or 0) - (m.get("created_at") or 0)) < 86400]
            if prev:
                picked = [(0.5, 0, max(prev, key=lambda o: o["id"]), "I learned them on the same day")]
        for score, _, o, why in picked:
            strengthen(robot.s, m["id"], o["id"], t, why, config.BRAIN_LINK_START * min(1.5, score))
            made += 1
        b["linked_at"], b["linked_id"] = m["racked_at"], m["id"]
    _trim(b)
    return made


def recheck(robot):
    """Once: drop word links the first version made from words that were denied ("not a mammal")."""
    b = st(robot.s)
    b["v"] = 2
    for k in list(b["links"]):
        why = b["links"][k][2]
        if "\u201c" not in why:
            continue
        word = why.split("\u201c")[1].split("\u201d")[0]
        ms = [robot.store.memory(e) for e in _ends(k)]
        if any(not m or word not in _features(m)[0] for m in ms):
            del b["links"][k]


def strengthen(s, a, b_, t, why="", amount=None):
    if a == b_:
        return
    b = st(s)
    k = _key(a, b_)
    amount = config.BRAIN_LINK_USE if amount is None else amount
    old = b["links"].get(k)
    if old:
        old[0] = round(min(1.0, old[0] + amount), 4)
        old[1] = t
    else:
        b["links"][k] = [round(min(1.0, amount), 4), t, why[:60]]


def _trim(b):
    links = b["links"]
    per = {}
    for k, v in links.items():
        for e in _ends(k):
            per.setdefault(e, []).append((v[0], k))
    drop = set()
    for e, ks in per.items():
        if len(ks) > config.BRAIN_LINKS_PER_MEMORY:
            for _, k in sorted(ks)[:len(ks) - config.BRAIN_LINKS_PER_MEMORY]:
                drop.add(k)
    for k in drop:
        links.pop(k, None)
    if len(links) > config.BRAIN_LINKS_MAX:
        for k, _ in sorted(links.items(), key=lambda kv: kv[1][0])[:len(links) - config.BRAIN_LINKS_MAX]:
            links.pop(k, None)


def neighbours(s, mid):
    out = []
    for k, v in st(s)["links"].items():
        a, b_ = _ends(k)
        if mid in (a, b_):
            out.append((b_ if a == mid else a, v[0], v[2]))
    return out


def dreamed(robot, a, b_, t):
    strengthen(robot.s, a, b_, t, "I dreamed them together", config.BRAIN_LINK_USE)


# ------------------------------------------------------------------ trains of thought (pondering)
def begin_ponder(robot, t):
    """He starts thinking things over: follow a link from what's on his mind. Returns a thought line or None."""
    s = robot.s
    b = st(s)
    b["ponder"] = None
    f = focus(s)
    start = None
    if f:
        start = robot.store.memory(f["mid"])
    if not start or start.get("forgotten_at") or start.get("hidden"):
        linked = [int(x) for k in b["links"] for x in _ends(k)]
        if not linked:
            return None
        start = robot.store.memory(robot.rng.choice(linked))
        if not start or start.get("forgotten_at") or start.get("hidden"):
            return None
    nbs = []
    for mid, w, why in neighbours(s, start["id"]):
        m = robot.store.memory(mid)
        if m and not m.get("forgotten_at") and not m.get("hidden") and not m.get("superseded_by") \
                and (m.get("topic") or "").lower() != (start.get("topic") or "").lower():
            nbs.append((w, m, why))
    back = (b["chain"][-1:] or [{}])[0].get("from_id")
    if len(nbs) > 1 and back:
        nbs = [x for x in nbs if x[1]["id"] != back] or nbs      # don't just bounce straight back
    if not nbs:
        return None
    total = sum(w for w, _, _ in nbs)
    r = robot.rng.uniform(0, total)
    for w, m, why in nbs:
        r -= w
        if r <= 0:
            break
    b["ponder"] = {"from": start["id"], "to": m["id"], "why": why}
    a_t, b_t = (start.get("topic") or "that")[:40], (m.get("topic") or "something")[:40]
    return robot.rng.choice([
        "%s... that reminds me of %s." % (a_t, b_t),
        "thinking about %s makes me think of %s. %s." % (a_t, b_t, why) if why else "%s and %s. hmm." % (a_t, b_t),
        "%s. and %s. are they the same kind of thing? I think so." % (a_t, b_t),
    ])


def finish_ponder(robot, t):
    """The thought he followed: the memory he was reminded of gets the usual recall boost. Returns it or None."""
    s = robot.s
    b = st(s)
    p = b.get("ponder")
    b["ponder"] = None
    if not p:
        return None
    m = robot.store.memory(p["to"])
    a = robot.store.memory(p["from"])
    if not m or m.get("forgotten_at") or m.get("hidden"):
        return None
    robot.reinforce(m, t, taught=False)
    strengthen(s, p["from"], p["to"], t)
    for it in b["mind"]:
        if it.get("mid") == p["from"]:
            it["w"] *= 0.6          # his thoughts move on
    think_of(s, t, "mem:%d" % m["id"], m.get("topic") or "a memory", "memory", mid=m["id"], w=0.9)
    line = "%s reminded me of %s" % ((a or {}).get("topic") or "something", m.get("topic") or "something")
    b["chain"].append({"at": t, "from": (a or {}).get("topic", ""), "to": m.get("topic", ""), "why": p.get("why", ""),
                       "from_id": p["from"]})
    del b["chain"][:-config.BRAIN_CHAIN_KEEP]
    if t - b.get("last_chain_event", 0) > config.BRAIN_CHAIN_EVENT_HOURS * 3600:
        b["last_chain_event"] = t
        robot.store.event(t, "thought", line + ".")
    return m


# ------------------------------------------------------------------ learning from experience
def action_started(robot, pick, t):
    s = robot.s
    st(s)["start"] = {"a": pick, "at": t, "needs": {k: s[k] for k in FEELINGS}}


def action_finished(robot, action, t):
    """Did that help? A small step toward what happened, per feeling (an average per hour)."""
    s = robot.s
    b = st(s)
    start = b.get("start")
    b["start"] = None
    if not start or start["a"] != action or action in NOT_LEARNED or s.get("working"):
        return
    hours = (t - start["at"]) / 3600.0
    if hours < 0.15:
        return
    if (s.get("last_visit_at") or 0) > start["at"]:
        return            # a visitor came: that, not the action, changed how he feels
    for k in FEELINGS:
        rate = (start["needs"][k] - s[k]) / hours        # how much better per hour (lower need = better)
        row = b["learn"].setdefault("%s:%s" % (action, k), [0.0, 0])
        row[0] = round(row[0] + config.BRAIN_LEARN_RATE * (rate - row[0]), 4)   # starts at 0: "no idea yet"
        row[1] += 1


def _helps(b, need):
    """{action: how much better than his other choices} for one feeling, from actions he tried enough."""
    rows = {k.split(":")[0]: v for k, v in b["learn"].items() if k.endswith(":" + need) and v[1] >= config.BRAIN_LEARN_MIN}
    if len(rows) < 3:
        return {}
    mean = sum(v[0] for v in rows.values()) / len(rows)
    return {a: v[0] - mean for a, v in rows.items()}


def pull(robot, scores, t):
    """A small lean toward what he has learned helps the feeling that is strongest now. Returns (action, need) or None."""
    s = robot.s
    b = st(s)
    if days(s, t) < config.BRAIN_LEARN_FROM_DAYS:
        return None
    lean = {}      # action -> (bonus, need): the strongest reason only, so it never adds up past BRAIN_PULL
    for need in FEELINGS:
        if s[need] < config.BRAIN_PRESSING:
            continue
        press = (s[need] - config.BRAIN_PRESSING) / (100.0 - config.BRAIN_PRESSING)
        for a, edge in _helps(b, need).items():
            if scores.get(a, -9) <= -1:
                continue
            bonus = config.BRAIN_PULL * press * max(-1.0, min(1.0, edge / config.BRAIN_EDGE_SCALE))
            if a not in lean or abs(bonus) > abs(lean[a][0]):
                lean[a] = (bonus, need)
    best = None
    for a, (bonus, need) in lean.items():
        scores[a] += bonus
        if bonus > 0.03 and (not best or bonus > best[2]):
            best = (a, need, bonus)
    return best[:2] if best else None


def why(action, need):
    return "he has learned it helps when he feels %s" % FEELING_WORD[need]


def nightly(robot, t):
    """Links fade a little; maybe he notices something he has learned (at most one every few days)."""
    s = robot.s
    b = st(s)
    f = 0.5 ** (1.0 / config.BRAIN_LINK_HALF_DAYS)
    for k in list(b["links"]):
        v = b["links"][k]
        v[0] = round(v[0] * f, 4)
        if v[0] < config.BRAIN_LINK_DROP:
            del b["links"][k]
    _fade_mind(b, t)
    if days(s, t) < config.BRAIN_LEARN_FROM_DAYS or t - b.get("last_insight", 0) < config.BRAIN_INSIGHT_GAP_DAYS * 86400:
        return None
    have = {i["key"] for i in b["insights"]}
    best = None
    for need in FEELINGS:
        for a, edge in _helps(b, need).items():
            key = "%s:%s" % (a, need)
            if a in ING and edge >= config.BRAIN_INSIGHT_EDGE and key not in have and (not best or edge > best[0]):
                best = (edge, key, a, need)
    # an old insight that stopped being true he lets go (quietly, one a night)
    for i in list(b["insights"]):
        a, need = i["key"].split(":")
        if _helps(b, need).get(a, 0) < config.BRAIN_INSIGHT_EDGE / 3:
            b["insights"].remove(i)
            robot.store.event(t, "thought", "I used to think %s helps %s. now I'm not so sure." % (ING.get(a, a), WHEN[need]))
            return None
    if not best:
        return None
    _, key, a, need = best
    line = "I've noticed %s helps %s." % (ING[a], WHEN[need])
    b["insights"].append({"key": key, "line": line, "at": t})
    del b["insights"][:-config.BRAIN_INSIGHTS_MAX]
    b["last_insight"] = t
    robot.store.event(t, "thought", line)
    return line


# ------------------------------------------------------------------ for the brain page
def public(robot, t):
    s = robot.s
    b = st(s)
    _fade_mind(b, t)
    edges = sorted(b["links"].items(), key=lambda kv: -kv[1][0])
    ids = set()
    for k, _ in edges:
        ids.update(_ends(k))
    mems = {}
    for m in robot.store.memories("forgotten_at IS NULL AND hidden=0", limit=100000) if ids else []:
        if m["id"] in ids:
            mems[m["id"]] = m.get("topic") or "?"
    shown = [(k, v) for k, v in edges if all(e in mems for e in _ends(k))][:config.BRAIN_WEB_SHOW]
    nodes = sorted({e for k, _ in shown for e in _ends(k)})
    return {
        "since": b["since"],
        "mind": [{"what": it["what"], "kind": it["kind"], "w": round(it["w"], 2)} for it in b["mind"]],
        "chain": [{k: c.get(k) for k in ("at", "from", "to", "why")} for c in reversed(b["chain"][-6:])],
        "web": {"nodes": [{"id": n, "topic": mems[n][:28]} for n in nodes],
                "edges": [{"a": _ends(k)[0], "b": _ends(k)[1], "w": round(v[0], 2), "why": v[2]} for k, v in shown]},
        "links": sum(1 for k in b["links"] if all(e in mems for e in _ends(k))),
        "insights": [{"line": i["line"], "at": i["at"]} for i in reversed(b["insights"])],
        "learning": days(s, t) >= config.BRAIN_LEARN_FROM_DAYS,
    }
