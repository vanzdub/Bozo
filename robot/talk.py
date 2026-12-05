"""Talking with Bozo like a conversation, not a form (added 2026-12-05 at the owner's request).

Two kinds of memory, both keyed only by the visitor's salted hash (never a typed name):

  * the conversation (RAM only, never written to disk): the last few lines of this
    chat, the question he just asked them, and how far in they are. It is gone
    after CONVO_IDLE_MIN minutes of quiet, or when the program restarts.
  * pals (database, small): what he remembers about someone he has chatted with
    across visits. No chat text. Only: how many chats, when, the last coarse
    feeling they told him ("good" / "low"), up to PAL_FAVS favourite things as one
    short safety-checked word each ("animal": "cats"), and up to PAL_TOPICS topics
    from *his own* memory that came up. At most PAL_MAX visitors, oldest dropped.

Nothing here touches needs, memories, fuel or progress. It only changes words.
"""
import re
from collections import deque

from . import safety

CONVO_IDLE_MIN = 30
CONVO_TURNS = 8
CONVO_MAX = 2000
PAL_MAX = 400
PAL_FAVS = 4
PAL_TOPICS = 5
PAL_KEY = "chat_pals"

# what he asks back. kind -> (slot or None, question)
FAVS = [("animal", "what's your favourite animal?"), ("food", "what's your favourite food? I can't eat, but I like hearing."),
        ("colour", "what's your favourite colour? mine is rust. obviously."),
        ("place", "what's your favourite place on Earth?"), ("season", "what's your favourite season on Earth?"),
        ("game", "what's your favourite game? I used to know some, I think.")]
GOOD = set("good great fine ok okay alright well happy awesome amazing nice excellent fantastic wonderful cool "
           "better super chill relaxed excited".split())
LOW = set("bad sad tired sick lonely bored stressed upset awful terrible meh exhausted sleepy angry worried "
          "down rough cold hurt".split())
YES = re.compile(r"^\s*(yes|yeah|yep|yup|sure|of course|i do|definitely|totally|absolutely|love (it|them)|kind of|sort of)\b", re.I)
NO = re.compile(r"^\s*(no|nope|nah|not really|i don'?t|never|not at all)\b", re.I)
FILLER = set("my favourite favorite is are it's its probably definitely really like love the a an i i'm im think "
             "would be maybe hmm um uh well oh so too also because".split())


class Talk:
    def __init__(self, store):
        self.store = store
        self.convos = {}

    # ------------------------------------------------------------ this conversation (RAM only)
    def convo(self, who, now):
        c = self.convos.get(who)
        if c is None or now - c["t"] > CONVO_IDLE_MIN * 60:
            c = {"turns": deque(maxlen=CONVO_TURNS), "ask": None, "n": 0, "t": now, "kinds": deque(maxlen=4),
                 "greeted": False}
            self.convos[who] = c
            if len(self.convos) > CONVO_MAX:
                for k, _ in sorted(self.convos.items(), key=lambda kv: kv[1]["t"])[:CONVO_MAX // 4]:
                    self.convos.pop(k, None)
        return c

    def heard(self, c, text, now):
        c["turns"].append(("visitor", text[:160]))
        c["n"] += 1
        c["t"] = now

    def said(self, c, text, now):
        c["turns"].append(("bozo", text[:200]))
        c["t"] = now

    # ------------------------------------------------------------ pals (database, tiny)
    def _pals(self):
        return self.store.get(PAL_KEY, {}) or {}

    def pal(self, who):
        return self._pals().get(who) if who else None

    def remember(self, who, now, feel=None, fav=None, topic=None, chatted=False):
        if not who:
            return
        pals = self._pals()
        p = pals.get(who) or {"n": 0, "first": now, "last": now, "favs": {}, "topics": []}
        if chatted:
            p["n"] += 1
            p["last"] = now
        if feel in ("good", "low"):
            p["feel"] = [feel, now]
        if fav:
            slot, word = fav
            word = clean_word(word)
            if word:
                p["favs"][slot] = word
                while len(p["favs"]) > PAL_FAVS:
                    p["favs"].pop(next(iter(p["favs"])))
        if topic:
            p["topics"] = [x for x in p["topics"] if x != topic][-(PAL_TOPICS - 1):] + [topic]
        pals[who] = p
        if len(pals) > PAL_MAX:
            for k, _ in sorted(pals.items(), key=lambda kv: kv[1].get("last", 0))[:len(pals) - PAL_MAX]:
                pals.pop(k, None)
        self.store.put(PAL_KEY, pals)


def feeling(text):
    """'good', 'low' or None from a short answer to 'how are you?'."""
    words = re.findall(r"[a-z']+", text.lower())
    neg = any(w in ("not", "don't", "isn't", "never", "no") for w in words)
    if any(w in LOW for w in words) or ("not" in words and any(w in GOOD for w in words)):
        return "low"
    if any(w in GOOD for w in words) and not neg:
        return "good"
    return None


def answer_word(text):
    """'my favourite is probably red pandas!' -> 'red pandas'. None if nothing sensible."""
    words = [w for w in re.findall(r"[a-z][a-z'-]*", text.lower()) if w not in FILLER]
    if len(words) > 3:      # "we went to the beach" -> "beach"
        from .smalltalk import keyword
        return clean_word(keyword(text) or "")
    words = words[:2]
    return clean_word(" ".join(words)) if words else None


def clean_word(word):
    word = (word or "").strip()[:24]
    if not word or not re.fullmatch(r"[a-z][a-z '-]*", word):
        return None
    ok, _ = safety.check_text(word, 24)
    return ok


def typing_ms(text, mood):
    """How long he 'types' a line: longer lines and a tired robot take longer."""
    ms = 450 + 26 * len(text)
    ms *= 1.6 if mood in ("drained", "sleepy") else 1.25 if mood == "muddled" else 0.85 if mood in ("proud", "restless") else 1
    return int(max(650, min(3200, ms)))


def ago_words(seconds):
    d = seconds / 86400
    if d < 0.5:
        return "earlier today"
    if d < 1.5:
        return "yesterday"
    if d < 7:
        return "a few days ago"
    if d < 21:
        return "last week" if d < 14 else "a couple of weeks ago"
    return "a while ago"
