"""His research rack: he draws what he read about on his own computer.

Added 2026-12-04 at the owner's request. When he gets up from his computer he
picks the page he liked best from that session and means to draw it. The next
time he chooses his easel (a page waiting makes it a little more tempting),
he draws that page instead of doodling an old lesson, and pins the picture on
his own research rack in the warehouse, by the back wall next to his desk.

Plain rules, no network, no key needed. The drawing is made by code from the
page's own title and short description (drawing.py), never copied from the
web. Like his reading, these drawings earn no fuel, add no lesson racks and
show no progress: they are just things he found himself. Page text is
untrusted data: it was cleaned when he read it and is shown escaped.
"""
import json

from . import config, drawing
from .textutil import clean_text, sentences

BADGE = "my own research"

LINES = {
    "start": ["drawing what I read about {t}, so I don't forget it.", "{t}! I liked that page. let me draw it.",
              "sketching {t} for my research rack.", "how does {t} go again? like this, I think."],
    "done": ["there. {t} goes on my research rack.", "pinned {t} up on my research rack. not bad!",
             "my drawing of {t} is finished. it's a bit wonky, like me."],
}


def _line(robot, key, title):
    return robot.rng.choice(LINES[key]).format(t=str(title)[:60])[:160]


def _liked(robot, page):
    """How much he liked a page: things he could draw, plus a little whim. The page he searched for counts more."""
    rows = robot.store.readings("id=?", (page["id"],), limit=1)
    objs = ((rows[0].get("drawing") or {}).get("objects") or []) if rows else []
    drawable = sum(1 for o in objs if o.get("s") != "blob")
    return drawable + (0.5 if page.get("first") else 0) + (0.3 if page.get("description") else 0) + robot.rng.random()


def _on_rack(store):
    return {r["title"].lower() for r in store.sketches(limit=config.RESEARCH_RACK_SLOTS)}


def queue_from_session(robot, trail):
    """He gets up from his computer: remember the page he liked best, to draw later."""
    if not trail:
        return None
    s = robot.s
    have = _on_rack(robot.store) | {x["title"].lower() for x in s.get("sketch_next") or []}
    pages = [dict(p, first=(i == 0)) for i, p in enumerate(trail) if p.get("id") and p["title"].lower() not in have]
    if not pages or robot.rng.random() >= config.SKETCH_CHANCE:
        return None
    best = max(pages, key=lambda p: _liked(robot, p))
    q = list(s.get("sketch_next") or [])
    q.append({"rid": best["id"], "title": clean_text(best["title"], 80)})
    s["sketch_next"] = q[-config.SKETCH_QUEUE:]
    return best


def waiting(s):
    return bool(s.get("sketch_next"))


def start(robot, now):
    """He chose his easel. If a page is waiting, he draws that. Returns the page's title or None."""
    s = robot.s
    q = s.get("sketch_next") or []
    s["sketch"] = q[0] if q else None
    if not q:
        return None
    s["topic"] = q[0]["title"]
    s["thought"] = _line(robot, "start", q[0]["title"])
    return q[0]["title"]


def finish(robot, t):
    """He finished at the easel: the picture goes on his research rack. Returns the sketch id or None."""
    s, store = robot.s, robot.store
    job = s.get("sketch")
    s["sketch"] = None
    if not job:
        return None
    s["sketch_next"] = [x for x in s.get("sketch_next") or [] if x["rid"] != job["rid"]]
    rows = store.readings("id=?", (job["rid"],), limit=1)
    if not rows:        # that page dropped out of his reading history long ago
        return None
    r = rows[0]
    if store.count_sketches("reading_id=?", (r["id"],)) or r["title"].lower() in _on_rack(store):
        return None
    desc = r.get("description") or ""
    first = (sentences(r.get("extract") or "", 1) or (r.get("extract") or ""))[:220]
    text = ("%s: %s" % (r["title"], desc or first))[:200]
    sid = store.add_sketch(ts=t, reading_id=r["id"], session=r.get("session") or 0, title=r["title"],
                           description=desc, text=first, url=r.get("url") or "", why=r.get("why") or "",
                           came_from=r.get("came_from") or "")
    spec = drawing.spec(2_000_000 + sid, text, [desc, first] if desc else [first], "confirmed",
                        robot.skill(), robot.mood(t), "fact")
    store.x("UPDATE sketches SET drawing=? WHERE id=?", (json.dumps(spec), sid))
    store.prune_sketches(config.SKETCHES_KEEP)
    s["sketches"] = s.get("sketches", 0) + 1
    s["thought"] = _line(robot, "done", r["title"])
    store.event(t, "sketch", "drew %s from his own reading and pinned it on his research rack" % r["title"])
    return sid


def _mine(why):
    """His reason, said by him: "he wants to find out about X himself" -> "I want to find out about X myself"."""
    words = {"he": "I", "he'd": "I'd", "he's": "I'm", "him": "me", "himself": "myself", "his": "my",
             "wants": "want", "wonders": "wonder", "wished": "wished", "saved": "saved", "promised": "promised"}
    return " ".join(words.get(w, w) for w in why.split())


def _wiki(url):
    return url if isinstance(url, str) and url.startswith("https://en.wikipedia.org/wiki/") else ""


def public(r, now):
    """What the page may show about one drawing on his research rack, with what he says about it."""
    from .tour import _when
    title, desc = r["title"], r.get("description") or ""
    tour = ["I read about %s on my own computer, %s, and drew it for my research rack." % (title, _when(r["ts"], now))]
    why = (r.get("why") or "").strip()
    if r.get("came_from"):
        tour.append("I got there by clicking a link on the %s page." % r["came_from"])
    elif why:
        tour.append("I looked it up because %s." % _mine(why).rstrip("."))
    if desc:
        tour.append("Wikipedia calls it “%s”." % desc.rstrip("."))
    if r.get("text"):
        tour.append("it says: “%s”" % r["text"])
    tour.append("nobody taught me this one. I found it myself, so it isn't a lesson. it's just mine.")
    url = _wiki(r.get("url"))
    return {"id": r["id"], "kind": "research", "text": title, "description": desc, "drawing": r.get("drawing"),
            "state": "fresh", "badge": BADGE, "verdict": "research", "by": "Bozo", "at": r["ts"],
            "sources": [{"url": url, "title": "Wikipedia: " + title}] if url else [], "tour": tour}


def rack(store, now, limit=None):
    """The newest drawings on his research rack, newest first."""
    n = min(int(limit or config.RESEARCH_RACK_SLOTS), 48)
    return [public(r, now) for r in store.sketches(limit=n)]
