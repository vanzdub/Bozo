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
# a verb relation ("has", "eats", "lives") whose subject swallowed an "is" sentence:
# "a bee is a flying insect that drinks nectar" is about a bee, not "bee is a flying insect that"
_SUBJECT_LEAK = re.compile(r"\b(is|are|was|were|that|which|who|whose)\b|[,;:]", re.I)
_LABEL = re.compile(r"^\s*([A-Za-z][\w' -]{0,40}?)\s*:\s*(.+)$", re.S)
_QUOTES = "\"'\u201c\u201d\u2018\u2019"


def strip_label(text):
    """'Bee: "A bee is a flying insect..."' -> 'A bee is a flying insect...'.

    Only when the label names what the rest is about (or the rest is quoted), so
    'Note: ...' style prefixes and real colons inside a sentence are left alone."""
    t = text.strip()
    m = _LABEL.match(t)
    if not m:
        return t
    label, rest = m.group(1), m.group(2).strip()
    quoted = rest[:1] in _QUOTES
    rest = rest.strip(_QUOTES + " ").strip()
    if not rest:
        return t
    lw = set(content_words(label))
    if quoted or (lw and lw <= set(content_words(rest))):
        return rest
    return t


def first_sentence(text):
    """The first sentence, unless that would cut a short abbreviation like 'St. Louis'."""
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"\u201c])", text.strip(), maxsplit=1)
    if len(parts) == 2 and len(parts[0].split()) >= 3:
        return parts[0]
    return text.strip()


def _clean_phrase(p):
    p = p.strip(" .!,;:'\"")
    p = _ARTICLES.sub("", p)
    return p.strip()


def parse_claim(text):
    """Return {"subject","relation","object","negated"} or None."""
    t = first_sentence(strip_label(text)).rstrip(".!")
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
        if rel not in ("is", "capital") and _SUBJECT_LEAK.search(subj):
            continue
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


# words that say how someone feels or that they're talking to him, never what about
_CHATTER = set("""
hey hi hello yo bozo robot buddy friend dude u ur want wanna tell telling told say saying know
let show think feel believe love like hate prefer opinion imo best worst favorite favourite
beautiful ugly awesome amazing boring cool stupid cute lovely nice good great greatest terrible
horrible delicious yummy gross overrated underrated should deserve better worse ever exist existed
existing time all ok okay lol haha guess honestly totally literally pretty super sooo soo so
""".split())
_ABOUT = re.compile(r"\babout\s+(?:the\s+|a\s+|an\s+)?([a-z][a-z' -]{1,40}?)(?=[,.;!?]|\s+(?:and|its|it's|that|which|because|is|are)\b|$)", re.I)
_NAME = re.compile(r"\b([A-Z][a-z'\-]+(?:\s+(?:of\s+|de\s+|van\s+)?[A-Z][a-z'\-]+){1,3})\b")


_HELLO_WORDS = {"hi", "hello", "hey", "yo", "hiya", "howdy", "greetings", "sup"}
_HELLO_FILL = {"doing", "going", "today", "there", "pal", "mate", "everyone", "morning", "evening", "day"}


def _chatty_hello(t):
    """'hey how are you my good friend' is a hello, not a fact to draw on his wall."""
    words = re.findall(r"[a-z']+", t.lower())
    if not words or words[0] not in _HELLO_WORDS or len(words) > 10:
        return False
    return all(w in _CHATTER or w in _HELLO_WORDS or w in _HELLO_FILL for w in content_words(t))


def subject(text):
    """What an opinion or story is about, for looking it up: a name, an 'about X', or plain words."""
    for m in _NAME.finditer(text):
        name = m.group(1)
        first = name.split()[0].lower()
        if first not in _CHATTER and first not in ("i", "the", "my", "a", "an"):
            return name
    m = _ABOUT.search(text)
    if m:
        ws = [w for w in content_words(m.group(1)) if w not in _CHATTER]
        if ws:
            return " ".join(ws[:2])
    ws = [w for w in content_words(text) if w not in _CHATTER]
    return " ".join(ws[:2])


def _split_clauses(text):
    return [c for c in re.split(r"[.;!]\s+|,\s+(?:it|they|he|she)\b|,\s+(?=(?:a|an|the)?\s*\w+\s+(?:is|are|was|were)\b)|\s+but\s+", text) if c.strip()]


def classify(text):
    """Return a dict: kind, claim (or None), topic (search words)."""
    t = strip_label(text)
    low = t.lower()
    out = {"kind": "fact", "claim": None, "topic": ""}
    if _GREETING.match(t) or _chatty_hello(t):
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
    elif out["kind"] in ("opinion", "story", "joke"):
        out["topic"] = subject(t)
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
