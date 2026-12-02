"""Warehouse tours: what Bozo says about one of his drawings when you click it.

Plain rules from the memory's own data (who taught it, when, what the
fact-check found, how well he still remembers it). Teacher names are visitor
text: the page shows this only with textContent, never as markup.
"""
import time

from . import config
from .engine import rack_state, strength
from .textutil import content_words, jaccard


def _when(ts, now):
    days = (now - ts) / 86400.0
    if days < 1 / 24:
        return "just now"
    if days < 1:
        return "earlier today"
    if days < 2:
        return "yesterday"
    if days < 14:
        return "%d days ago" % days
    if days < 60:
        return "%d weeks ago" % (days // 7)
    if days < 730:
        return "%d months ago" % (days // 30)
    return "%d years ago" % (days // 365)


def _date(ts):
    return time.strftime("%b %d, %Y", time.localtime(ts)).replace(" 0", " ")


def lines(m, now):
    """A few short sentences in Bozo's voice about this rack."""
    state = rack_state(m, now)
    if state == "dusty":
        return ["this shelf is empty. there used to be a drawing here.",
                "I forgot what it was. if someone teaches me again, I'll draw it again."]
    who = m.get("teacher_name") or "a visitor"
    when = _when(m.get("created_at") or now, now)
    kind, verdict = m.get("kind"), m.get("verdict")
    out = []
    if kind == "dream":
        out.append("I dreamed this, %s. I don't know what it means." % when)
        out += [f for f in (m.get("facts") or [])[:2]]
    elif kind == "belief":
        out.append("this one is my own guess. I worked it out myself, %s." % when)
        out.append("nobody has told me if it's right. if it's wrong, please correct me!")
    else:
        if kind == "correction":
            out.append("%s corrected me about this, %s. I had it wrong before." % (who, when))
        else:
            out.append("%s taught me this, %s (%s)." % (who, when, _date(m.get("created_at") or now)))
        out.append("they said: “%s”" % m.get("text", ""))
        if verdict == "confirmed":
            note = (m.get("note") or "").strip().rstrip(".")
            src = (m.get("sources") or [{}])[0].get("title")
            out.append(("I looked up \u201c%s\u201d and it checked out." % src) if src else "I looked it up and it checked out.")
            same = jaccard(set(content_words(note)), set(content_words(m.get("text", "")))) > 0.6
            if note and len(note) < 140 and not note.startswith("the article") and not same:
                out.append("the archive says: %s." % note)
        elif verdict == "partly":
            out.append("I looked it up. part of it matched, so I keep it with a question mark.")
        elif verdict == "unclear":
            out.append("I found something about it, but I couldn't tell if it was right.")
        elif verdict == "unverified":
            out.append("I haven't been able to look it up yet.")
        elif verdict == "uncheckable":
            out.append("I can't check things like this, so it lives on the shelf of things people told me.")
    taught = m.get("times_taught") or 1
    if taught > 1:
        out.append("people have reminded me of it %d times." % (taught - 1))
    if (m.get("hl_mult") or 1) >= config.CORE_MEMORY_AT:
        out.append("I think about this one a lot. it's a core memory now.")
    elif state == "fading" or strength(m, now) < 0.25:
        out.append("it's getting blurry. I hope someone reminds me.")
    elif strength(m, now) > 0.8 and kind not in ("dream", "belief"):
        out.append("I remember it clearly.")
    return out[:6]
