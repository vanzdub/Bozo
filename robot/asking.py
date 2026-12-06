"""He asks you about lessons he isn't sure of, and remembers your answer
(added 2026-12-06 at the owner's request).

When a lesson came back "partly true", "unclear" or "unverified", or is only his own
guess, he may ask a visitor in the chat: "someone told me X. is that right?". The
answer (yes, no, not sure) is kept per lesson, once per visitor (by salted hash).

Answers are opinions, not facts: they never change a verdict, fuel or progress
(the fact-check alone does that). They only show on the page ("3 people said yes"),
and thinking about it refreshes the memory a little, like when he recalls it himself.
"""
import re

from . import config

ASK = ["someone told me \"{x}\". is that right?", "can I ask you something? is it true that {x}?",
       "I'm not sure about this one: \"{x}\". what do you think?", "the archive wasn't sure: \"{x}\". is it true?"]
SAID = {"yes": ["oh good! I'll remember you said yes. I'll still keep checking, though.",
                "thank you! that makes me feel a bit surer.", "yes? *happy beeps* I'll write down that you said so."],
        "no": ["oh no. I'll remember you said no. I'll keep looking into it.",
               "hmm. thank you for telling me. I'll be careful with that one.", "no? ok. I'm glad I asked."],
        "unsure": ["that's ok. I'm not sure either. we can wonder together.", "nobody is sure! it's a mystery then.",
                   "ok. maybe I'll ask somebody else too."]}
YES = re.compile(r"^\s*(yes|yeah|yep|yup|true|right|correct|that'?s right|it is|they are|of course|sure|definitely)\b", re.I)
NO = re.compile(r"^\s*(no|nope|nah|false|wrong|not true|it'?s not|it isn'?t|they aren'?t|that'?s wrong|incorrect)\b", re.I)
UNSURE = re.compile(r"^\s*(i'?m not sure|not sure|maybe|dunno|i don'?t know|idk|no idea|perhaps|kind of|sort of)\b", re.I)


def _checks(s):
    return s.setdefault("checks", {})


def candidates(store, limit=12):
    return store.memories(
        "forgotten_at IS NULL AND hidden=0 AND superseded_by IS NULL AND kind IN ('fact','correction','belief') "
        "AND (kind='belief' OR verdict IN ('partly','unclear','unverified')) AND length(text) < 140",
        order="id DESC", limit=limit)


def pick(robot, who, t):
    """A question about a shaky lesson for this visitor, or None."""
    if robot.rng.random() >= config.CHECK_ASK_CHANCE:
        return None
    ch = _checks(robot.s)
    key = (who or "")[:16]
    for m in candidates(robot.store):
        c = ch.get(str(m["id"])) or {}
        if key and key in c.get("who", []):
            continue
        if t - c.get("asked_at", 0) < config.CHECK_AGAIN_HOURS * 3600:
            continue
        c = ch.setdefault(str(m["id"]), {"yes": 0, "no": 0, "unsure": 0, "who": [], "asked_at": 0})
        c["asked_at"] = t
        x = m["text"].rstrip(".!? ")
        x = x[:1].lower() + x[1:] if not x[:2].isupper() else x
        _trim(ch)
        return {"kind": "check", "mid": m["id"], "text": robot.rng.choice(ASK).format(x=x)}
    return None


def _trim(ch):
    if len(ch) > config.CHECK_KEEP:
        for k in sorted(ch, key=lambda k: ch[k].get("asked_at", 0))[:len(ch) - config.CHECK_KEEP]:
            del ch[k]


def answer(robot, ask, text, who, t):
    """Their answer: (line, emote), or None if it isn't an answer."""
    low = (text or "").strip()
    kind = "unsure" if UNSURE.search(low) else "yes" if YES.search(low) else "no" if NO.search(low) else None
    if not kind:
        return None
    c = _checks(robot.s).setdefault(str(ask["mid"]), {"yes": 0, "no": 0, "unsure": 0, "who": [], "asked_at": t})
    key = (who or "")[:16]
    if key and key not in c["who"]:
        c["who"].append(key)
        del c["who"][:-50]
        c[kind] += 1
    m = robot.store.memory(ask["mid"])
    if m and not m.get("forgotten_at"):
        robot.reinforce(m, t, taught=False)     # he thought about it again: like recalling it himself
    return robot.rng.choice(SAID[kind]), {"yes": "happy", "no": "think", "unsure": "shrug"}[kind]


def public(robot):
    out = []
    ch = _checks(robot.s)
    for k, c in sorted(ch.items(), key=lambda kv: -kv[1].get("asked_at", 0)):
        if not (c["yes"] or c["no"] or c["unsure"]):
            continue
        m = robot.store.memory(int(k))
        if not m or m.get("hidden"):
            continue
        out.append({"text": m["text"], "yes": c["yes"], "no": c["no"], "unsure": c["unsure"]})
        if len(out) >= 8:
            break
    return out
