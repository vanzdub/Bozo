"""His own computer: when he chooses to entertain himself, he browses Wikipedia.

Two halves, so the engine stays pure:

* `start_session(robot, now)` runs inside the engine when the rules (or the AI,
  from the rules' menu) pick "browse". No network: it only decides what he
  wants to read and why (his open question, a book he wished for, a link he
  saved last time, something a visitor taught him, or one of his own
  starter wonders).
* `Computer.tick(now)` runs in the server loop. While he sits at the computer
  it reads one page every few minutes: first a Wikipedia search for his topic,
  then links he clicks on the page he just read. Like a real browser, but
  only Wikipedia (owner's choice 2026-12-03): the fixed search, summary and
  links endpoints in research.py. Visitor URLs are never fetched.

Everything read is untrusted data: cleaned, filtered, capped, stored and shown
escaped. A page never changes what he does. What he reads earns no fuel, adds
no lesson racks (he may draw a page for his own research rack, robot/sketches.py) and shows no progress; it is badged "read it myself on Wikipedia".
If it is about something he was taught, that memory is refreshed (he
remembers it better), the same as pondering it.
"""
from . import config, drawing
from .research import ResearchUnavailable
from .textutil import clean_text, normalize, sentences

BADGE = "read it myself on Wikipedia"

LINES = {
    "first": ["searching Wikipedia for “{q}”...", "typing “{q}” into the search box. one key at a time.",
              "let's see what Wikipedia says about {q}."],
    "read": ["reading about {t}. {d}", "oh! {t}. {d}", "{t}: {d} huh."],
    "click": ["ooh, a link to {t}. click!", "{f} mentions {t}. what's that? *click*",
              "following a link from {f} to {t}..."],
    "nothing": ["Wikipedia had nothing on “{q}”. strange.", "no page for “{q}”. maybe I spelled it wrong."],
    "offline": ["my computer can't reach Earth's network right now.", "no signal on my computer. I'll try again soon."],
    "tired": ["that's enough reading for today. my eyes are buzzing.", "I've read so much today. saving the rest for later."],
    "end": ["what a trail: {trail}.", "from {a} all the way to {b}. the internet is big."],
}


def _line(robot, key, **kw):
    kw = {k: str(v)[:70] for k, v in kw.items()}
    return robot.rng.choice(LINES[key]).format(**kw)[:160]


# ------------------------------------------------------------------ engine side (no network)
def _recent_titles(store, now, days=3):
    return {r["title"].lower() for r in store.readings("ts > ?", (now - days * 86400,), limit=300)}


def options(robot, now):
    """What he might want to read, with how much he wants it and why. Plain rules, no visitor text as orders."""
    s, store = robot.s, robot.store
    recent = _recent_titles(store, now)
    out = []
    from . import promises
    pr = promises.next_topic(s)
    if pr:      # a promise to a visitor comes first, even if he read about it lately
        return [(9.0, pr["topic"], "he promised a visitor he'd look up %s" % pr["topic"], pr["id"])]
    from . import notes
    n = notes.next_note(robot, now)
    if n:       # a note a visitor stuck on his screen (robot/notes.py): one per sitting
        return [(8.0, n["topic"], "%s left a note on his computer about %s" % (n["name"] or "a visitor", n["topic"]),
                 0, n["id"])]
    q = s.get("question") or {}
    if q.get("topic"):
        out.append((3.0, q["topic"], "he wants to find out about %s himself" % q["topic"]))
    for w in s.get("wants") or []:
        if w.get("key") == "book" and w.get("status") == "open" and w["text"].startswith("a book about "):
            t = w["text"][len("a book about "):]
            out.append((3.0, t, "he wished for a book about %s, so he looks it up" % t))
    for t in (s.get("browse_next") or [])[-3:]:
        out.append((2.0, t, "he saved a link about %s last time" % t))
    rows = store.memories("forgotten_at IS NULL AND hidden=0 AND kind IN ('fact','correction') AND "
                          "verdict IN ('confirmed','partly') AND superseded_by IS NULL", order="RANDOM()", limit=2)
    for m in rows:
        out.append((1.5, m["topic"], "someone taught him about %s and he wants to know more" % m["topic"]))
    t = robot.rng.choice(config.STARTER_TOPICS)
    out.append((1.0, t, "he wonders about %s" % t))
    return [o for o in out if o[1] and o[1].lower() not in recent] or out[-1:]


def start_session(robot, now):
    """He sits down at his computer. Decide what to look up. Returns the reason."""
    s = robot.s
    opts = options(robot, now)
    pick = robot.rng.choices(opts, [o[0] for o in opts])[0]
    weight, topic, why = pick[:3]
    s["browse_seq"] = s.get("browse_seq", 0) + 1
    s["browse"] = {"session": s["browse_seq"], "query": clean_text(topic, 60), "why": why[:120], "trail": [],
                   "next_at": now + 60, "pages": 0, "done": False, "note": "", "at": now,
                   "promise": pick[3] if len(pick) > 3 else 0, "note_id": pick[4] if len(pick) > 4 else 0}
    if topic in (s.get("browse_next") or []):
        s["browse_next"].remove(topic)
    return why


def end_session(robot, now):
    """He gets up from the computer."""
    s = robot.s
    b = s.get("browse")
    if not b or b.get("ended"):
        return
    b["done"] = b["ended"] = True
    from . import sketches
    sketches.queue_from_session(robot, b["trail"])     # the page he liked best, to draw later
    trail = [p["title"] for p in b["trail"]]
    if len(trail) >= 2:
        robot.store.event(now, "browse", "browsed Wikipedia: " + " → ".join(trail)[:250])


# ------------------------------------------------------------------ server side (the only part that reads pages)
class Computer:
    def __init__(self, robot, researcher, allow_call=None):
        self.robot = robot
        self.store = robot.store
        self.researcher = researcher
        self.allow_call = allow_call

    def pages_today(self, now):
        from .engine import day_key
        return self.store.counter_get("browse_pages", day_key(now))

    def _fetch(self, title, query, now):
        from .engine import day_key
        key = "browse:" + (title or "?" + (query or "")).lower()[:120]
        hit = self.store.cache_get(key)
        if hit and now - hit["fetched_at"] < config.BROWSE_CACHE_DAYS * 86400:
            return hit["result"]
        before = getattr(self.researcher, "calls", 0)
        page = self.researcher.browse(title=title, query=query)
        used = getattr(self.researcher, "calls", 0) - before
        if used and not hasattr(self.researcher, "allow_call"):
            self.store.counter_add("lookups", day_key(now), used)     # fakes: count calls too
        self.store.cache_put(key, now, page.get("found", False), page)
        return page

    def _next_link(self, b, now):
        """The link he clicks: one named in the lead of the page he just read, that he hasn't read lately."""
        last = b["trail"][-1]
        seen = {p["title"].lower() for p in b["trail"]} | _recent_titles(self.store, now, 1)
        links = [l for l in last.get("links") or [] if l.lower() not in seen]
        if not links:
            return None
        return self.robot.rng.choice(links[:4])

    def tick(self, now):
        """Read one page if it's time. Returns the reading id, or None."""
        from .engine import day_key
        r = self.robot
        s = r.s
        b = s.get("browse")
        if s.get("action") != "browse" or not b or b.get("done") or r.catching_up or now < b.get("next_at", 0):
            return None
        if self.pages_today(now) >= config.BROWSE_PAGES_PER_DAY:
            b["done"], b["note"] = True, "read enough for today"
            s["thought"] = _line(r, "tired")
            return None
        if b["pages"] >= config.BROWSE_PAGES_PER_SESSION:
            b["done"] = True
            return None
        title, query = None, b["query"]
        if b["trail"]:
            title = self._next_link(b, now)
            if not title:
                b["done"], b["note"] = True, "no more links to follow"
                return None
        if self.allow_call is not None and not self.allow_call():
            b["next_at"], b["note"] = now + 30 * 60, "no signal"
            return None
        try:
            page = self._fetch(title, query, now)
        except ResearchUnavailable:
            b["next_at"], b["note"] = now + 10 * 60, "no signal"
            s["thought"] = _line(r, "offline")
            return None
        b["note"] = ""
        if not page.get("found") or not page.get("extract"):
            if not b["trail"]:
                b["done"] = True
                s["thought"] = _line(r, "nothing", q=query)
                self.store.event(now, "browse", "searched Wikipedia for “%s” and found nothing" % query)
                if b.get("promise"):
                    from . import promises
                    promises.keep(r, b["promise"], {}, now)
                if b.get("note_id"):
                    from . import notes
                    s["thought"] = notes.read(r, b["note_id"], None, None, now) or s["thought"]
            else:     # a dead link: forget it and try another one next time
                b["trail"][-1]["links"] = [l for l in b["trail"][-1].get("links") or [] if l != title]
                b["next_at"] = now + 60
            return None
        return self._read(page, b, now, came_from=b["trail"][-1]["title"] if b["trail"] else "")

    def _read(self, page, b, now, came_from):
        from .engine import day_key
        r, s = self.robot, self.robot.s
        t, desc = page["title"], page.get("description") or ""
        first = (sentences(page["extract"], 1) or page["extract"])[:220]
        links = (page.get("links") or [])[:8]
        rid = self.store.add_reading(ts=now, session=b["session"], title=t, description=desc,
                                     extract=page["extract"][:600], url=page.get("url") or "", came_from=came_from,
                                     why=b["why"] if not came_from else "a link on the %s page" % came_from,
                                     links=links)
        spec = drawing.spec(1_000_000 + rid, ("%s: %s" % (t, desc or first))[:200], [desc, first] if desc else [first],
                            "confirmed", r.skill(), r.mood(now), "fact")
        reminded = self._remind(t, now)
        self.store.update_reading(rid, drawing=spec, reminded=reminded["id"] if reminded else None)
        self.store.counter_add("browse_pages", day_key(now), 1)
        self.store.put("readings_total", int(self.store.get("readings_total", 0) or 0) + 1)
        b["trail"].append({"id": rid, "title": t, "url": page.get("url") or "", "description": desc,
                           "text": first, "links": links})
        b["pages"] += 1
        b["next_at"] = now + config.BROWSE_PAGE_EVERY_MIN * 60
        # sometimes he saves an interesting link for another day
        rest = [l for l in links[4:] if l not in (s.get("browse_next") or [])]
        if rest and r.rng.random() < 0.3:
            s["browse_next"] = ((s.get("browse_next") or []) + [r.rng.choice(rest)])[-5:]
        if came_from:
            s["thought"] = _line(r, "click", f=came_from, t=t)
        else:
            s["thought"] = _line(r, "read", t=t, d=(desc or "huh").rstrip(".") + ".")
            self.store.event(now, "browse", "looked up “%s” on his computer and read about %s" % (b["query"], t))
            if b.get("promise"):
                from . import promises
                if promises.keep(r, b["promise"], page, now):
                    s["thought"] = ("found it! I'll tell them about %s next time they visit." % t)[:160]
            if b.get("note_id"):
                from . import notes
                s["thought"] = notes.read(r, b["note_id"], page, rid, now) or s["thought"]
        if reminded:
            self.store.event(now, "browse", "reading about %s reminded him of what %s taught him" % (
                t, reminded.get("teacher_name") or "a visitor"))
        self.store.prune_readings()
        return rid

    def _remind(self, title, now):
        """Reading about something he was taught refreshes that memory (no fuel, nothing new on the racks)."""
        key = normalize(title) or title.lower()
        rows = self.store.memories("topic=? AND forgotten_at IS NULL AND hidden=0 AND superseded_by IS NULL AND "
                                   "kind IN ('fact','correction') AND racked_at IS NOT NULL", (key,), limit=1)
        if not rows:
            return None
        self.robot.reinforce(rows[0], now, taught=False)
        for k, v in config.BROWSE_REMIND_FX.items():
            self.robot.s[k] = max(0.0, min(100.0, self.robot.s[k] + v))
        return rows[0]

    # ------------------------------------------------------------ what the page shows
    def view(self, now):
        s = self.robot.s
        b = s.get("browse") or {}
        on = s.get("action") == "browse" and not b.get("ended")
        trail = b.get("trail") or []
        cur = trail[-1] if trail else None
        return {
            "on": on, "query": b.get("query", ""), "why": b.get("why", ""), "note": b.get("note", ""),
            "trail": [{"title": p["title"], "url": p["url"]} for p in trail],
            "page": {"title": cur["title"], "url": cur["url"], "description": cur["description"],
                     "text": cur["text"], "links": cur["links"][:6]} if cur else None,
            "searching": on and not trail and not b.get("done"),
            "pages_today": self.pages_today(now), "saved": (s.get("browse_next") or [])[-5:],
            "badge": BADGE, "notes": notes_public(s, now),
            "read_total": int(self.store.get("readings_total", 0) or 0) or self.store.count_readings(),
        }


def notes_public(s, now):
    from . import notes
    return notes.public(s, now)


def history(store, before=None, limit=20):
    """His whole reading history, newest first, a page at a time (the site's "What he's read")."""
    where, args = "1=1", []
    if before:
        where, args = "id < ?", [int(before)]
    return [{"id": r["id"], "session": r.get("session"), "title": r["title"], "url": r.get("url") or "",
             "description": r.get("description") or "", "came_from": r.get("came_from") or "",
             "why": r.get("why") or "", "at": r["ts"], "reminded": bool(r.get("reminded"))}
            for r in store.readings(where, args, limit=min(int(limit), 50))]


def public_reading(r):
    return {"title": r["title"], "description": r.get("description") or "", "url": r.get("url") or "",
            "text": (sentences(r.get("extract") or "", 1) or "")[:220], "came_from": r.get("came_from") or "",
            "why": r.get("why") or "", "at": r["ts"], "drawing": r.get("drawing"), "badge": BADGE,
            "reminded": bool(r.get("reminded"))}
