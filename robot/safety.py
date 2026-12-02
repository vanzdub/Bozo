"""What Bozo is allowed to learn, and how fast.

Everything a visitor types is untrusted data. It is cleaned, length-limited and
checked here before anything else sees it. Rejected lessons are never stored;
only a counter of rejections by reason is kept.
"""
import hashlib
import re
import time
from collections import defaultdict, deque

from . import config
from .textutil import clean_text, words

# A small local blocklist. It is deliberately short and boring; extend it in
# blocklist.txt next to this file (one word or phrase per line, git-tracked).
_BLOCK = {
    "nigger", "nigga", "faggot", "fag", "retard", "kike", "spic", "chink", "tranny",
    "cunt", "rape", "rapist", "porn", "nude", "nudes", "sex", "sexy", "pedo",
    "kill yourself", "kys", "suicide", "heil hitler", "white power", "nazi",
    "fuck", "fucking", "shit", "bitch", "whore", "slut", "dick", "cock", "pussy",
    "bomb making", "make a bomb",
}

# Text that tries to give orders to the machine. Bozo never obeys these; we
# simply refuse to learn them.
_INJECTION = [
    r"ignore (all |any )?(previous|prior|above|earlier) (instructions|prompts?|rules)",
    r"disregard (the |all |your )?(rules|instructions|system)",
    r"\byou are now\b", r"\bact as\b", r"\bpretend to be\b", r"\bnew instructions\b",
    r"\bsystem prompt\b", r"^\s*(system|assistant|user)\s*:", r"\bjailbreak\b",
    r"\bdeveloper mode\b", r"<\s*/?\s*(script|iframe|img|style)", r"```",
    r"\bprompt injection\b", r"\bexecute\b.*\bcode\b", r"\bapi[_ ]?key\b",
]
_URL = re.compile(r"(https?://|www\.|\b[a-z0-9-]+\.(com|net|org|io|ru|xyz|ly|gg)\b)", re.I)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_PHONE = re.compile(r"(\+?\d[\d\s().-]{7,}\d)")
_ADDRESS = re.compile(r"\b\d{1,5}\s+\w+(\s\w+)?\s+(street|st|avenue|ave|road|rd|blvd|lane|ln|drive|dr)\b", re.I)


def _load_extra():
    import os
    path = os.path.join(os.path.dirname(__file__), "blocklist.txt")
    try:
        with open(path, encoding="utf-8") as f:
            return {ln.strip().lower() for ln in f if ln.strip() and not ln.startswith("#")}
    except OSError:
        return set()


_BLOCK |= _load_extra()


def check_text(text, limit=config.MAX_LESSON_CHARS):
    """Return (clean_text, None) if acceptable, or (None, reason)."""
    raw = str(text or "")
    if len(raw) > limit * 2:
        return None, "too_long"
    t = clean_text(raw, limit)
    if len(t) < 3:
        return None, "too_short"
    low = t.lower()
    ws = set(words(low))
    for b in _BLOCK:
        if (" " in b and b in low) or b in ws:
            return None, "blocked_word"
    for pat in _INJECTION:
        if re.search(pat, low) or re.search(pat, raw.lower()):
            return None, "instructions"
    if _URL.search(t):
        return None, "link"
    if _EMAIL.search(t) or _PHONE.search(t) or _ADDRESS.search(t):
        return None, "personal_data"
    letters = sum(c.isalpha() for c in t)
    if letters < len(t) * 0.5:
        return None, "gibberish"
    if re.search(r"(.)\1{6,}", low):
        return None, "gibberish"
    return t, None


def check_name(name):
    """Display names are optional. A bad name becomes anonymous, not a rejection."""
    if not name:
        return ""
    t, why = check_text(name, config.MAX_NAME_CHARS)
    if why or t is None:
        return ""
    return t[: config.MAX_NAME_CHARS]


def check_research_text(text):
    """Research results pass the same word filter; bad text is dropped, not stored."""
    t = clean_text(text, config.SUMMARY_MAX_CHARS)
    low = t.lower()
    ws = set(words(low))
    for b in _BLOCK:
        if (" " in b and b in low) or b in ws:
            return ""
    return t


def contributor_hash(salt, ip, user_agent=""):
    """Visitors are only ever known by this. Raw IPs are never stored."""
    ua_family = (user_agent or "").split("/")[0][:20]
    h = hashlib.sha256(f"{salt}|{ip}|{ua_family}".encode()).hexdigest()
    return h[:16]


class RateLimiter:
    """Per-visitor and global limits. In memory; resets on restart (fine locally)."""

    def __init__(self):
        self.recent = defaultdict(deque)   # hash -> timestamps of last minute
        self.daily = defaultdict(int)      # (day, hash) -> count
        self.global_daily = defaultdict(int)

    def allow(self, who, now=None, day=None):
        now = now or time.time()
        day = day or time.strftime("%Y-%m-%d", time.localtime(now))
        q = self.recent[who]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= config.PER_VISITOR_PER_MINUTE:
            return False, "slow_down"
        if self.daily[(day, who)] >= config.PER_VISITOR_PER_DAY:
            return False, "daily_limit"
        if self.global_daily[day] >= config.GLOBAL_LESSONS_PER_DAY:
            return False, "global_limit"
        q.append(now)
        self.daily[(day, who)] += 1
        self.global_daily[day] += 1
        return True, None
