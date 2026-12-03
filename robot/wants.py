"""Things Bozo wishes for, each caused by something that really happened to him.

Plain rules notice the cause (a dust storm, a nearly empty battery, a worn
body with no spare parts, a long quiet stretch, a question nobody answered...)
and he adds a want with "what brought it on". The owner can grant a want from
the admin page, and he is told ("someone gave me a cover for my solar panel!").
Nobody granting it for WANT_LET_GO_DAYS: he lets it go. A granted want becomes
a real object in his world (robot/belongings.py) with one small effect that
fits it. Still no fuel, no progress, no change to the rules of his world.
"""
from . import belongings, config

# key: what he wants ({topic} is filled in for book)
CATALOGUE = {
    "panel_cover": "a cover to keep the dust off my solar panel",
    "battery": "a bigger battery",
    "parts_box": "a box of spare parts",
    "oil": "a can of oil for my squeaky joints",
    "company": "someone to talk to on quiet days",
    "dictionary": "a dictionary, for things that don't add up",
    "second_bench": "a second workbench",
    "telescope": "a telescope, so I can find Earth through the haze",
    "radio": "a stronger radio",
    "book": "a book about {topic}",
    "shelf": "a bigger shelf for the things people leave me",
    "lamp": "a lamp for the warehouse at night",
}
THANKS = ["someone gave me {thing}! thank you, thank you!", "{thing}! for me? I'll take good care of it.",
          "I asked for {thing} and now I have it. I didn't think anyone was listening."]
LET_GO = ["I've stopped wishing for {thing}. maybe one day.", "I don't need {thing} so much now."]


def _sol(robot, t):
    from . import mars
    return mars.sols_between(robot.s.get("born_at", t), t) + 1


def notice(robot, key, t, why, topic=""):
    """He wants something because of `why`. Returns the new want or None."""
    s = robot.s
    wants = s.setdefault("wants", [])
    text = CATALOGUE[key].format(topic=topic or "that")
    if key == "book" and any(w["key"] == "book" and w["status"] == "open" for w in wants):
        return None               # one book at a time
    for w in wants:
        if w["text"] != text:
            continue
        if w["status"] in ("open", "granted"):
            return None           # already wishing for it, or has it
        if t - w.get("done_at", 0) < config.WANT_AGAIN_DAYS * 86400:
            return None
    if sum(1 for w in wants if w["status"] == "open") >= config.MAX_OPEN_WANTS:
        return None
    s["want_seq"] = s.get("want_seq", 0) + 1
    w = {"id": s["want_seq"], "key": key, "text": text, "why": why[:160], "at": t, "status": "open",
         "sol": _sol(robot, t)}
    if key == "book":
        w["topic"] = (topic or "that")[:40]
    wants.append(w)
    del wants[:-40]
    robot.store.event(t, "want", "I wish I had %s. (%s)" % (text, why))
    return w


def check(robot, t):
    """State-based causes, checked as he lives (cheap: only reads his state)."""
    s = robot.s
    if s["battery"] < 6:
        notice(robot, "battery", t, "my battery ran almost empty on sol %d" % _sol(robot, t))
    if s["wear"] > 60 and s["parts"] == 0:
        notice(robot, "parts_box", t, "my body got rattly and I had no spare parts left")
    elif s["wear"] > 50:
        notice(robot, "oil", t, "my joints started to squeak")
    last = s.get("last_visit_at") or s.get("born_at", t)
    if t - last > 2 * 86400:
        notice(robot, "company", t, "nobody visited for %d days" % ((t - last) // 86400))
    if len(s.get("work") or []) > config.WORKBENCH:
        notice(robot, "second_bench", t, "so many lessons came at once that they had to wait in line")


def grant(robot, wid, t, note=""):
    s = robot.s
    for w in s.get("wants") or []:
        if w["id"] == wid and w["status"] == "open":
            w["status"], w["done_at"], w["note"] = "granted", t, note[:140]
            belongings.give(robot, w, t)
            for k, v in config.GRANT_FX.items():
                s[k] = max(0.0, min(100.0, s[k] + v))
            line = robot.rng.choice(THANKS).format(thing=w["text"])
            s["thought"] = line[:160]
            robot.store.event(t, "granted", line + (" (%s)" % note if note else ""))
            return w
    return None


def let_go(robot, wid, t, reason="let go"):
    for w in robot.s.get("wants") or []:
        if w["id"] == wid and w["status"] == "open":
            w["status"], w["done_at"] = "let go", t
            robot.store.event(t, "want", robot.rng.choice(LET_GO).format(thing=w["text"]))
            return w
    return None


def review(robot, t):
    """Nightly: old wishes nobody granted are let go."""
    for w in list(robot.s.get("wants") or []):
        if w["status"] == "open" and t - w["at"] > config.WANT_LET_GO_DAYS * 86400:
            let_go(robot, w["id"], t)


def public(s):
    order = {"open": 0, "granted": 1, "let go": 2}
    rows = sorted(s.get("wants") or [], key=lambda w: (order.get(w["status"], 3), -w["at"]))
    return [{"id": w["id"], "text": w["text"], "why": w["why"], "status": w["status"], "at": w["at"],
             "sol": w.get("sol"), "note": w.get("note", ""), "done_at": w.get("done_at"),
             "where": belongings.THINGS.get(w["key"], ("", ""))[0],
             "does": belongings.THINGS.get(w["key"], ("", ""))[1]} for w in rows[:15]]
