"""Small text helpers shared by safety, novelty and fact-checking."""
import html
import re
import unicodedata

STOPWORDS = set("""
a an the is are was were be been being am of to in on at by for with from as and or
but if then so that this these those it its it's they them their there here he she
his her him we us our you your i me my mine do does did done has have had having not
no yes very really just also too can could would should will shall may might must
about into over under than like what which who whom whose when where why how all any
some each every much many more most few lot lots thing things one ones called named
""".split())

_TAG = re.compile(r"<[^>]*>")
_SPACE = re.compile(r"\s+")
_WORD = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")


def clean_text(text, limit):
    """Plain, single-line, length-limited text. Removes markup and control chars."""
    text = unicodedata.normalize("NFKC", str(text or ""))
    text = html.unescape(text)
    text = _TAG.sub(" ", text)
    text = "".join(ch for ch in text if ch.isprintable())
    text = _SPACE.sub(" ", text).strip()
    return text[:limit]


def words(text):
    return _WORD.findall(text.lower())


def stem(w):
    """Very light stemming so 'dogs' and 'dog' match."""
    for suf in ("ies", "es", "s"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


def root(w):
    """Stronger stemming for fact-checking only: 'flying', 'flies' and 'fly' match,
    as do 'collects'/'collecting', 'makes'/'making'. Not used for stored keys."""
    w = stem(w)
    if len(w) > 5 and w.endswith("ing"):
        w = w[:-3]
    elif len(w) > 4 and w.endswith("ied"):
        w = w[:-3] + "y"
    elif len(w) > 4 and w.endswith("ed"):
        w = w[:-2]
    elif len(w) > 4 and w.endswith("es") and w[-3] in "sxzh":
        w = w[:-2]
    elif len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]
    if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "aeiouls":
        w = w[:-1]                    # running -> runn -> run
    if len(w) > 3 and w.endswith("e"):
        w = w[:-1]                    # make / making -> mak
    if len(w) > 2 and w.endswith("y"):
        w = w[:-1] + "i"              # fly / flies / flying -> fli
    return w


def roots(text):
    return [root(w) for w in words(text) if w not in STOPWORDS and len(w) > 1]


def content_words(text):
    return [stem(w) for w in words(text) if w not in STOPWORDS and len(w) > 1]


def normalize(text):
    return " ".join(content_words(text))


def shingles(text, n=2):
    ws = content_words(text)
    if len(ws) < n:
        return set(ws)
    return {" ".join(ws[i:i + n]) for i in range(len(ws) - n + 1)} | set(ws)


def jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def sentences(text, n):
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(parts[:n])
