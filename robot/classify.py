"""Work out what kind of thing a visitor said, with simple rules.

Kinds: fact, correction, opinion, joke, story, question, greeting.
For facts and corrections we also pull out a rough claim:
    subject  relation  object   (and whether it is negated)
e.g. "A dog is a small horse" -> ("dog", "is", "small horse").
"""
import re

from .textutil import content_words

_ARTICLES = re.compile(r"^(a|an|the|some|all|every|most)\s+", re.I)
_Q_START = re.compile(r"^(what|who|whom|why|how|when|where|which|is|are|do|does|did|can|could|will|would|should)\b", re.I)
_GREETING = re.compile(r"^(hi|hello|hey|yo|hiya|howdy|good (morning|evening|afternoon|night)|greetings)\b[\s!.,]*\w{0,12}[\s!.]*$", re.I)
_CORRECTION = re.compile(r"^(no+|nope|actually|not quite|wrong|that's not|thats not|that is not|incorrect|correction)\b[\s,:!.-]*", re.I)
_OPINION = re.compile(
    r"\b(i think|i feel|i believe|i love|i like|i hate|i prefer|in my opinion|imo|"
    r"best|worst|favou?rite|beautiful|ugly|awesome|amazing|boring|cool|stupid|cute|lovely|"
    r"nice|good boy|good girl|the greatest|terrible|horrible|delicious|yummy|gross|"
    r"overrated|underrated|should|deserves?|better than|worse than)\b", re.I)
_JOKE = re.compile(r"\b(lol|lmao|haha+|hehe|jk|joke|knock knock|why did the|rofl|xd)\b", re.I)
_STORY = re.compile(r"^(i|i'm|im|my|we|our|yesterday|today i|last (week|night|year))\b", re.I)

# order matters: the first matching relation wins
_RELATIONS = [
    ("born", r"^(?P<s>.+?)\s+(?:was|were)\s+born\s+(?:in|on)\s+(?P<o>.+)$"),
    ("located", r"^(?P<s>.+?)\s+(?:is|are|was|were)\s+(?:located|found|situated)\s+in\s+(?P<o>.+)$"),
    ("capital", r"^(?P<s>.+?)\s+(?:is|was)\s+the\s+capital\s+of\s+(?P<o>.+)$"),
    ("lives", r"^(?P<s>.+?)\s+(?:lives?|live)\s+in\s+(?P<o>.+)$"),
    ("made_of", r"^(?P<s>.+?)\s+(?:is|are)\s+made\s+(?:of|from)\s+(?P<o>.+)$"),
    ("created", r"^(?P<s>.+?)\s+(?:invented|wrote|painted|composed|discovered|built|founded|created)\s+(?P<o>.+)$"),
    ("has", r"^(?P<s>.+?)\s+(?:has|have|had)\s+(?P<o>.+)$"),
    ("can", r"^(?P<s>.+?)\s+(?:can|could)\s+(?P<o>.+)$"),
    ("eats", r"^(?P<s>.+?)\s+(?:eats?|drinks?)\s+(?P<o>.+)$"),
    ("is", r"^(?P<s>.+?)\s+(?:is|are|was|were|'s)\s+(?P<o>.+)$"),
    ("verb", r"^(?P<s>(?:[Tt]he\s+)?(?:[A-Z][\w'-]*(?:\s+[A-Z][\w'-]*)*|[a-z][\w'-]*))\s+(?P<o>[a-z][\w'-]*\b.*)$"),
]
_NEG = re.compile(r"^(not|never|n't)\s+", re.I)


def _clean_phrase(p):
    p = p.strip(" .!,;:'\"")
    p = _ARTICLES.sub("", p)
    return p.strip()


def parse_claim(text):
    """Return {"subject","relation","object","negated"} or None."""
    t = text.strip().rstrip(".!")
    t = re.sub(r"\b(isn't|is not)\b", "is not", t, flags=re.I)
    t = re.sub(r"\b(aren't|are not)\b", "are not", t, flags=re.I)
    t = re.sub(r"\b(wasn't|was not)\b", "was not", t, flags=re.I)
    t = re.sub(r"\b(can't|cannot)\b", "can not", t, flags=re.I)
    t = re.sub(r"\b(doesn't|don't) have\b", "has not", t, flags=re.I)
    for rel, pat in _RELATIONS:
        m = re.match(pat, t, flags=re.I if rel != "verb" else 0)
        if not m:
            continue
        subj = _clean_phrase(m.group("s"))
        obj = m.group("o").strip()
        neg = False
        if _NEG.match(obj):
            neg = True
            obj = _NEG.sub("", obj)
        obj = _clean_phrase(obj)
        if not subj or not obj or len(subj.split()) > 6:
            continue
        return {"subject": subj, "relation": rel, "object": obj, "negated": neg}
    return None


def _split_clauses(text):
    return [c for c in re.split(r"[.;!]\s+|,\s+(?:it|they|he|she)\b|,\s+(?=(?:a|an|the)?\s*\w+\s+(?:is|are|was|were)\b)|\s+but\s+", text) if c.strip()]


def classify(text):
    """Return a dict: kind, claim (or None), topic (search words)."""
    t = text.strip()
    low = t.lower()
    out = {"kind": "fact", "claim": None, "topic": ""}
    if _GREETING.match(t):
        out["kind"] = "greeting"
        return out
    if t.endswith("?") or (_Q_START.match(t) and "?" in t):
        out["kind"] = "question"
        out["topic"] = " ".join(content_words(t)[:4])
        return out
    if _JOKE.search(low):
        out["kind"] = "joke"
    elif _CORRECTION.match(t):
        out["kind"] = "correction"
        body = _CORRECTION.sub("", t, count=1)
        # prefer a positive clause ("a dog is a mammal") over a negative one
        claims = [c for c in (parse_claim(x) for x in _split_clauses(body)) if c]
        pos = [c for c in claims if not c["negated"]]
        out["claim"] = (pos or claims or [None])[0]
        if out["claim"] is None:
            out["kind"] = "opinion" if _OPINION.search(low) else "story"
    elif _OPINION.search(low):
        out["kind"] = "opinion"
    elif _STORY.match(t):
        out["kind"] = "story"
    else:
        c = parse_claim(t)
        if c is None:
            # no recognisable claim: still a fact-ish statement if it has substance
            out["kind"] = "fact" if len(content_words(t)) >= 2 else "story"
        out["claim"] = c
    if out["claim"]:
        out["topic"] = out["claim"]["subject"]
    else:
        out["topic"] = " ".join(content_words(t)[:3])
    return out


def substance(text):
    """0.2..1.0: longer, more specific statements carry more knowledge."""
    ws = content_words(text)
    distinct = len(set(ws))
    s = 0.2 + min(distinct, 10) * 0.06
    if re.search(r"\d", text):
        s += 0.1
    if re.search(r"\b[A-Z][a-z]+", text[1:]):
        s += 0.1
    return round(min(1.0, s), 3)
