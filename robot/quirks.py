"""Little habits: mannerisms he picks up on his own, a favourite spot and a morning routine
(added 2026-12-04 at the owner's request).

These are small and visible, and different from habits.py (which notices *what*
he does at a time of day). Plain rules:

* **Mannerisms.** Each one has a trigger in his real state (content while his
  hands are busy: he hums; muddled: he fiddles with his bow tie; pondering: he
  taps his antenna; lonely: he counts his rivets; a dusty or windy day: he
  wipes his eye lens; in the greenhouse: he talks to his plants; at the sky
  spot at night: he waves at Earth). While the trigger holds there is a small
  chance each minute he does it for a minute or two (shown in 3D and in his
  thought bubble). Done on QUIRK_DAYS different days within QUIRK_WINDOW_DAYS,
  it becomes *his* ("hums an old show tune while he works") and he does it
  more often. Not done for QUIRK_FORGET_DAYS, he grows out of it.
* **Favourite spot.** Minutes spent somewhere while content or proud add up
  (fading a little each night). The place with clearly the most becomes his
  favourite and pulls a little (FAV_PULL). Places set by needs (his dock, the
  solar panel, the racks when lessons arrive) don't count.
* **Morning routine.** The first thing he does after waking, if it's the same
  on ROUTINE_DAYS of the last 7 mornings, becomes his routine and pulls at his
  first choice of the morning.

Words and small pulls only: no fuel, no memories, no progress.
"""
import time

from . import config, planner

# key: (how the page says it, how he says it, thought line, 3D pose)
QUIRKS = {
    "hum": ("hums an old show tune while he works", "hum an old show tune while I work",
            "hm-hm-hmmm... la la... hmmm.", "hum"),
    "bowtie": ("fiddles with his bow tie when things don't add up", "fiddle with my bow tie when things don't add up",
               "*straightens bow tie* *straightens it again*", "bowtie"),
    "antenna": ("taps his antenna when he's thinking", "tap my antenna when I'm thinking",
                "*tap tap* ...thinking... *tap*", "antenna"),
    "rivets": ("counts the rivets on his arm when it's quiet", "count the rivets on my arm when it's quiet",
               "one rivet, two rivets, three... I lost count again.", "rivets"),
    "lens": ("wipes his eye lens after a dusty day", "wipe my eye lens after a dusty day",
             "*squeak squeak* there. I can see again. mostly.", "lens"),
    "plants": ("talks to his plants", "talk to my plants", "and how are YOU today, little sprout?", "plants"),
    "wave": ("waves goodnight to Earth", "wave goodnight to Earth", "goodnight, Earth. *waves*", "wave"),
}
HANDS = ("draw", "tinker", "sort_racks", "garden")
NEED_SPOTS = ("sleep", "recharge", "sort_racks")


def _day(t):
    return time.strftime("%Y-%m-%d", time.localtime(t))


def triggers(robot, t):
    """The mannerisms that fit right now."""
    from .engine import is_night
    from . import weather
    s = robot.s
    a = s["action"]
    if a == "sleep":
        return []
    mood = robot.mood(t)
    out = []
    if mood in ("content", "proud") and a in HANDS:
        out.append("hum")
    if mood == "muddled" or s["confusion"] > 55:
        out.append("bowtie")
    if a == "ponder" or (a == "research" and s["curiosity"] > 60):
        out.append("antenna")
    if mood == "lonely" or s["loneliness"] > 65:
        out.append("rivets")
    v = weather.now_view(t)
    if (v["sky"] == "windy" or robot.storm_strength(t) > 0) and a not in ("wander", "visit"):
        out.append("lens")
    if a == "garden":
        out.append("plants")
    if a == "watch_sky" and is_night(t):
        out.append("wave")
    return out


def step(robot, t, minutes):
    s = robot.s
    q = s.setdefault("quirks", {"seen": {}, "mine": [], "now": None})
    cur = q.get("now")
    if cur and t >= cur["until"]:
        q["now"] = None
        cur = None
    if cur:
        return
    mine = {m["key"] for m in q["mine"]}
    for key in triggers(robot, t):
        p = config.QUIRK_CHANCE * (3 if key in mine else 1) * minutes
        if robot.rng.random() < p:
            q["now"] = {"key": key, "until": t + robot.rng.randint(*config.QUIRK_MIN) * 60}
            days = q["seen"].setdefault(key, [])
            d = _day(t)
            if d not in days:
                days.append(d)
                del days[:-30]
            if not robot.catching_up and robot.rng.random() < 0.5:
                s["thought"] = QUIRKS[key][2]
            break


def doing(s, t):
    q = (s.get("quirks") or {}).get("now")
    return q["key"] if q and t < q["until"] else ""


def observe_place(robot, t, minutes):
    """Happy minutes per place, for his favourite spot."""
    s = robot.s
    a = s["action"]
    if a in NEED_SPOTS or s.get("working"):
        return
    if robot.mood(t) not in ("content", "proud", "wistful"):
        return
    fav = s.setdefault("fav", {"mins": {}, "spot": None})
    fav["mins"][a] = fav["mins"].get(a, 0) + minutes


def observe_wake(robot, t, prev, pick):
    """The first thing he does after a night's sleep."""
    from .engine import is_night
    if prev != "sleep" or pick in NEED_SPOTS or is_night(t):
        return
    s = robot.s
    r = s.setdefault("routine", {"firsts": [], "action": None})
    d = _day(t)
    if r["firsts"] and r["firsts"][-1][0] == d:
        return
    r["firsts"] = (r["firsts"] + [[d, pick]])[-7:]
    r["woke"] = d


def first_choice(s, t, prev):
    """Is this his first choice of the morning (so the routine pulls)?"""
    from .engine import is_night
    return prev == "sleep" and not is_night(t) and (s.get("routine") or {}).get("woke") != _day(t)


def pull(s, t, prev):
    """{action: extra} from his favourite spot and morning routine."""
    out = {}
    fav = (s.get("fav") or {}).get("spot")
    if fav:
        out[fav] = out.get(fav, 0) + config.FAV_PULL
    r = (s.get("routine") or {}).get("action")
    if r and first_choice(s, t, prev):
        out[r] = out.get(r, 0) + config.ROUTINE_PULL
    return out


def review(robot, t):
    """Nightly: picked-up and grown-out-of mannerisms, the favourite spot, the routine. Returns event lines."""
    s = robot.s
    q = s.setdefault("quirks", {"seen": {}, "mine": [], "now": None})
    lines = []
    window = _day(t - config.QUIRK_WINDOW_DAYS * 86400)
    forget = _day(t - config.QUIRK_FORGET_DAYS * 86400)
    have = {m["key"] for m in q["mine"]}
    for key, days in q["seen"].items():
        n = len([d for d in days if d >= window])
        if key not in have and n >= config.QUIRK_DAYS:
            q["mine"].append({"key": key, "since": t, "line": QUIRKS[key][0]})
            lines.append("I caught myself doing it again: I %s. I think that's a thing I do now." % QUIRKS[key][1])
    for m in list(q["mine"]):
        days = q["seen"].get(m["key"]) or []
        if not days or max(days) < forget:
            q["mine"].remove(m)
            lines.append("I don't %s any more. I must have grown out of it." % QUIRKS[m["key"]][1])
    fav = s.setdefault("fav", {"mins": {}, "spot": None})
    ranked = sorted(fav["mins"].items(), key=lambda kv: -kv[1])
    new = None
    if ranked and ranked[0][1] >= config.FAV_MIN and (len(ranked) < 2 or ranked[0][1] >= 1.3 * ranked[1][1]):
        new = ranked[0][0]
    elif fav.get("spot") and fav["mins"].get(fav["spot"], 0) >= config.FAV_MIN * 0.6:
        new = fav["spot"]           # keeps the old favourite until another clearly wins
    if new != fav.get("spot"):
        if new:
            lines.append("I think %s is my favourite spot." % planner.PLACES.get(new, new).replace("his ", "my "))
        fav["spot"] = new
    for k in list(fav["mins"]):
        fav["mins"][k] *= config.FAV_DECAY
        if fav["mins"][k] < 1:
            del fav["mins"][k]
    r = s.setdefault("routine", {"firsts": [], "action": None})
    counts = {}
    for _d, a in r["firsts"]:
        counts[a] = counts.get(a, 0) + 1
    best = max(counts, key=counts.get) if counts else None
    newr = best if best and counts[best] >= config.ROUTINE_DAYS else (
        r.get("action") if r.get("action") and counts.get(r["action"], 0) >= config.ROUTINE_DAYS - 2 else None)
    if newr != r.get("action"):
        if newr:
            lines.append("I start most mornings the same way now: I %s first." % planner.VERBS.get(newr, newr).replace("his ", "my "))
        r["action"] = newr
    for line in lines:
        robot.store.event(t, "quirk", line)
    return lines


def public(s, t):
    q = s.get("quirks") or {}
    fav = (s.get("fav") or {}).get("spot")
    r = (s.get("routine") or {}).get("action")
    now = doing(s, t)
    return {"mine": [m["line"] for m in q.get("mine") or []],
            "now": now, "now_text": QUIRKS[now][0].split(" when ")[0].split(" while ")[0].split(" after ")[0] if now else "",
            "pose": QUIRKS[now][3] if now else "",
            "favourite": planner.PLACES.get(fav, "") if fav else "", "favourite_action": fav or "",
            "routine": ("starts most mornings: " + planner.VERBS.get(r, r)) if r else ""}
