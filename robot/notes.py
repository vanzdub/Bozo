"""Notes on his computer: Wikipedia pages visitors leave for him to read (DESIGN.md s41).

Added 2026-12-08 at the owner's request: "make it so anyone can view bozo's computer and put
stuff on it so he can research and bring up his fun and curiosity levels", and "keep track on
what he reads".

A visitor types a Wikipedia topic, or pastes an English Wikipedia link, and it is stuck on his
screen as a little note. Plain rules decide everything:

* Only a topic name ever reaches his computer. A link is turned into its article title here and
  never fetched: his computer only uses the fixed Wikipedia endpoints in research.py, as before.
  Any other kind of link is refused. Special pages (User:, Talk:, File:, ...) are refused.
* The topic goes through the same word filter, injection and personal-data checks as a lesson.
* Limits: a few notes per visitor a day, at most two of theirs waiting at once, a cap for
  everyone a day, and a small screen (NOTES_WAITING_MAX). Duplicates are merged.
* A new note makes him a little curious and a little less lonely (someone thought of him),
  but only the first few notes of a day count, so nobody can pump his needs.
* He still reads in his own time: when he next sits at his computer the oldest note is what he
  most likely looks up, one note per sitting, a handful a day. Reading it is ordinary reading:
  no fuel, no lessons, no progress. It's badged "read it myself on Wikipedia" and the note's
  sender gets a thank-you in the log by their optional name (never their hash).
* Notes not read in NOTE_EXPIRE_DAYS fall off the screen.
"""
import re
import urllib.parse

from . import config, safety
from .textutil import clean_text, normalize

NOTE_FX = {"curiosity": 5, "loneliness": -3}        # someone left him something to read
NOTE_READ_FX = {"loneliness": -3, "confusion": -1}  # he read it, and it was from a friend
NOTES_FX_PER_DAY = 4         # only the first few notes a day move his needs
NOTES_WAITING_MAX = 24       # notes stuck on his screen at once
NOTES_PER_VISITOR_WAITING = 2
NOTES_PER_VISITOR_PER_DAY = 3
NOTES_PER_DAY = 60           # for everyone together
NOTES_READ_PER_DAY = 6       # he reads at most this many visitors' notes a day (slow, on purpose)
NOTE_EXPIRE_DAYS = 21
NOTE_BROWSE_PULL = 0.08      # a note waiting makes his computer a little more tempting
TOPIC_MAX = 80
KEEP = 80                    # notes kept in his state (read ones too, for the page)

WIKI_LINK = re.compile(r"^https?://(?:en\.)?(?:m\.)?wikipedia\.org/wiki/([^?#\s]+)", re.I)
ANY_LINK = re.compile(r"(https?://|www\.|\.[a-z]{2,4}/)", re.I)
NAMESPACES = ("special", "user", "user talk", "talk", "file", "image", "category", "template", "help", "portal",
              "wikipedia", "wp", "draft", "module", "mediawiki", "media", "book", "timedtext", "project")

MESSAGES = {
    "ok": "stuck on his screen! he'll read it when he next sits at his computer.",
    "dup": "someone already left him that one. he'll get to it.",
    "read_lately": "he read about that very recently. try something new?",
    "link": "only English Wikipedia links (en.wikipedia.org/wiki/...) or a plain topic, please.",
    "special": "that's not an article. try a normal Wikipedia topic.",
    "bad": "he can't use that one. try a different topic?",
    "too_short": "that's a bit short. try a topic name, like Volcano.",
    "full": "his screen is full of notes right now. come back when he's read a few!",
    "yours": "you already have notes waiting on his screen. let him read those first.",
    "today": "that's enough notes from you for today. thank you!",
    "busy": "lots of notes today already! come back tomorrow.",
}


def topic_from(text):
    """A visitor's text -> (article title or topic, None) or (None, reason). Never fetches anything."""
    raw = str(text or "").strip()[:400]
    if not raw:
        return None, "too_short"
    m = WIKI_LINK.match(raw)
    if m:
        title = urllib.parse.unquote(m.group(1)).replace("_", " ")
    elif ANY_LINK.search(raw):
        return None, "link"
    else:
        title = raw
    title = re.sub(r"\s+", " ", title).strip(" .,;!?\"'")
    if ":" in title and title.split(":", 1)[0].strip().lower() in NAMESPACES:
        return None, "special"
    if title.lower().startswith(("list of", "lists of", "index of")):
        return None, "special"
    t, why = safety.check_text(title, TOPIC_MAX)
    if why:
        return None, "too_short" if why == "too_short" else "bad"
    return clean_text(t, TOPIC_MAX), None


def _day(now):
    from .engine import day_key
    return day_key(now)


def _key(topic):
    return normalize(topic) or topic.lower()


def waiting(s, now=None):
    """Notes still on his screen, oldest first. Old ones fall off."""
    out = []
    for n in s.get("notes") or []:
        if n["status"] != "waiting":
            continue
        if now and now - n["at"] > NOTE_EXPIRE_DAYS * 86400:
            n["status"] = "fell off"
            continue
        out.append(n)
    return out


def leave(robot, who, name, text, now):
    """A visitor sticks a note on his screen. Returns (ok, message key)."""
    s, store = robot.s, robot.store
    if store.is_banned(who):
        return False, "bad"
    topic, why = topic_from(text)
    if not topic:
        return False, why
    day = _day(now)
    mine = [n for n in waiting(s, now) if n["who"] == who]
    if store.counter_get("notes_from:" + who, day) >= NOTES_PER_VISITOR_PER_DAY:
        return False, "today"
    if len(mine) >= NOTES_PER_VISITOR_WAITING:
        return False, "yours"
    if store.counter_get("notes", day) >= NOTES_PER_DAY:
        return False, "busy"
    k = _key(topic)
    for n in waiting(s, now):
        if _key(n["topic"]) == k:
            return False, "dup"
    recent = store.readings("ts > ?", (now - 2 * 86400,), limit=200)
    if any(_key(r["title"]) == k for r in recent):
        return False, "read_lately"
    if len(waiting(s, now)) >= NOTES_WAITING_MAX:
        return False, "full"
    s["note_seq"] = s.get("note_seq", 0) + 1
    n = {"id": s["note_seq"], "who": who, "name": safety.check_name(name)[:config.MAX_NAME_CHARS], "topic": topic,
         "at": now, "status": "waiting"}
    s.setdefault("notes", []).append(n)
    _tidy(s)
    store.counter_add("notes_from:" + who, day, 1)
    store.counter_add("notes", day, 1)
    if store.counter_get("notes_fx", day) < NOTES_FX_PER_DAY:
        store.counter_add("notes_fx", day, 1)
        for k2, v in NOTE_FX.items():
            s[k2] = max(0.0, min(100.0, s[k2] + v))
    if s.get("action") != "sleep":
        s["thought"] = ("ooh, someone stuck a note on my screen: “%s”!" % topic)[:160]
    store.event(now, "note", "%s stuck a note on his computer: “%s”" % (n["name"] or "a visitor", topic))
    return True, "ok"


def _tidy(s):
    notes = s.get("notes") or []
    keep_waiting = [n for n in notes if n["status"] == "waiting"]
    done = [n for n in notes if n["status"] != "waiting"]
    s["notes"] = sorted(done[-(KEEP - len(keep_waiting)):] + keep_waiting, key=lambda n: n["id"]) \
        if len(notes) > KEEP else notes


def next_note(robot, now):
    """The note he'd read next, if he still has room for one today."""
    if robot.store.counter_get("notes_read", _day(now)) >= NOTES_READ_PER_DAY:
        return None
    w = waiting(robot.s, now)
    return w[0] if w else None


def pull(robot, now):
    return NOTE_BROWSE_PULL if waiting(robot.s, now) else 0.0


def _find(s, nid):
    for n in s.get("notes") or []:
        if n["id"] == nid:
            return n
    return None


def read(robot, nid, page, rid, now):
    """He read the page for note `nid` (or found nothing). Returns the thought, or None."""
    s = robot.s
    n = _find(s, nid)
    if not n or n["status"] != "waiting":
        return None
    robot.store.counter_add("notes_read", _day(now), 1)
    n["read_at"] = now
    who = n["name"] or "a visitor"
    if not page or not page.get("found"):
        n["status"] = "nothing"
        robot.store.event(now, "note", "looked up the note %s left (“%s”) but Wikipedia had nothing" % (who, n["topic"]))
        return ("hmm, I couldn't find “%s” on Wikipedia. sorry, %s." % (n["topic"], who))[:160]
    n["status"], n["title"], n["reading"] = "read", page.get("title") or n["topic"], rid
    for k, v in NOTE_READ_FX.items():
        s[k] = max(0.0, min(100.0, s[k] + v))
    robot.store.event(now, "note", "read the page %s left on his computer: %s" % (who, n["title"]))
    return robot.rng.choice([
        "a page someone left me! %s. %s" % (n["title"], "thank you, %s!" % who if n["name"] else "thank you, whoever you are!"),
        "reading the note from %s: %s. this is fun." % (who, n["title"]),
        "%s left me %s to read. I never would have found it myself!" % (who, n["title"]),
    ])[:160]


def public(s, now):
    """What the website shows: notes on his screen and ones he read lately. No hashes."""
    def pub(n):
        return {"id": n["id"], "topic": n["topic"], "from": n["name"] or "a visitor", "at": n["at"],
                "status": n["status"], "title": n.get("title") or "", "read_at": n.get("read_at")}
    w = waiting(s, now)
    done = [n for n in s.get("notes") or [] if n["status"] in ("read", "nothing")]
    return {"waiting": [pub(n) for n in w], "read": [pub(n) for n in done[-8:]][::-1],
            "max": NOTES_WAITING_MAX}
