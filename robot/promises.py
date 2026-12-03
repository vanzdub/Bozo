"""Promises to visitors: "I don't know, but I'll look that up for you."

When a visitor asks him about something he knows nothing about (in chat), or
asks him to look something up, he promises to read about it on his own
computer. The promise is tied to the visitor's salted hash (the same one that
already counts their lessons), never to a typed name, so nobody can collect
someone else's answer by using their name.

The next time he sits at his computer an open promise is the first thing he
reads (robot/computer.py). When he has read the page he keeps the promise:
what he read is stored with it. On the visitor's next visit (their hash, not
their name) he tells them. Not kept in PROMISE_DROP_DAYS: he says sorry and
lets it go. No fuel, no memories: reading for someone is still only reading.
"""
import re

from . import config
from .textutil import clean_text, content_words

ASK = re.compile(r"\b(?:can|could|would|will) you (?:please )?(?:look up|find out about|read about|search for|check)\s+(.+)"
                 r"|^(?:please )?(?:look up|find out about|read about)\s+(.+)", re.I)


def topic_from(text):
    """'can you look up volcanoes?' -> 'volcanoes'. None if nothing sensible is left."""
    m = ASK.search(text.strip())
    raw = (m.group(1) or m.group(2)) if m else ""
    raw = re.sub(r"\b(for me|please|thanks|thank you)\b", " ", raw, flags=re.I)
    words = content_words(raw)[:4]
    return clean_text(" ".join(words), 60) if words else None


def _open(s):
    return [p for p in s.get("promises") or [] if p["status"] == "open"]


def make(robot, who, name, topic, t):
    """Promise to look `topic` up for this visitor. Returns (promise, is_new) or (None, False) if he can't."""
    s = robot.s
    topic = clean_text(topic or "", 60).strip()
    if not topic or not who:
        return None, False
    for p in _open(s):
        if p["who"] == who and p["topic"].lower() == topic.lower():
            return p, False
    if sum(1 for p in _open(s) if p["who"] == who) >= config.PROMISES_PER_VISITOR or \
            len(_open(s)) >= config.PROMISES_MAX_OPEN:
        return None, False
    s["promise_seq"] = s.get("promise_seq", 0) + 1
    p = {"id": s["promise_seq"], "who": who, "name": (name or "")[:24], "topic": topic, "at": t, "status": "open"}
    s.setdefault("promises", []).append(p)
    del s["promises"][:-40]
    robot.store.event(t, "promise", "promised %s I'd look up %s." % (name or "a visitor", topic))
    return p, True


def next_topic(s):
    """The oldest open promise, for his computer."""
    ps = _open(s)
    return min(ps, key=lambda p: p["at"]) if ps else None


def keep(robot, pid, page, t):
    """He read a page for promise `pid`. Store what he found."""
    for p in robot.s.get("promises") or []:
        if p["id"] == pid and p["status"] == "open":
            first = (page.get("extract") or "").split(". ")[0][:220]
            p.update(status="kept", kept_at=t, title=(page.get("title") or "")[:80], url=page.get("url") or "",
                     found=first)
            robot.store.event(t, "promise", "kept a promise: looked up %s for %s." % (p["topic"], p["name"] or "a visitor"))
            return p
    return None


def for_visitor(s, who):
    return [p for p in s.get("promises") or [] if p["who"] == who and p["status"] == "kept"]


def told(robot, who, t):
    """He told this visitor what he found. Returns what he told."""
    out = []
    for p in for_visitor(robot.s, who):
        p["status"], p["told_at"] = "told", t
        out.append(p)
    if out:
        robot.store.event(t, "promise", "told %s what I found out about %s." % (
            out[0]["name"] or "a visitor", ", ".join(p["topic"] for p in out)))
    return out


def report_line(p):
    if p.get("found"):
        return "you asked me about %s. I looked it up on my computer! here's what I read: \"%s.\"" % (p["topic"], p["found"].rstrip("."))
    return "you asked me about %s. I looked it up, but Wikipedia didn't have a page about it. sorry!" % p["topic"]


def review(robot, t):
    """Nightly: promises he never got to are let go, with a sorry; old ones are tidied away."""
    s = robot.s
    for p in s.get("promises") or []:
        if p["status"] == "open" and t - p["at"] > config.PROMISE_DROP_DAYS * 86400:
            p["status"], p["dropped_at"] = "dropped", t
            robot.store.event(t, "promise", "I never got round to looking up %s for %s. I'm sorry." % (
                p["topic"], p["name"] or "a visitor"))
        elif p["status"] == "kept" and t - p.get("kept_at", t) > config.PROMISE_TELL_DAYS * 86400:
            p["status"] = "untold"     # they never came back to hear it


def public(s):
    """For the brain page: no hashes, no names (a promise is between him and one visitor)."""
    word = {"open": "promised, not done yet", "kept": "looked it up, waiting to tell them",
            "told": "looked it up and told them", "dropped": "never got round to it", "untold": "looked it up, they never came back"}
    rows = sorted(s.get("promises") or [], key=lambda p: (p["status"] != "open", -p["at"]))[:8]
    return [{"topic": p["topic"], "status": p["status"], "status_text": word.get(p["status"], p["status"]),
             "at": p["at"], "title": p.get("title", "")} for p in rows]


def mine(s, who):
    rows = [p for p in s.get("promises") or [] if p["who"] == who]
    return [{"topic": p["topic"], "status": p["status"], "at": p["at"], "title": p.get("title", ""),
             "url": p.get("url", ""), "found": p.get("found", "")} for p in rows[-10:]]
