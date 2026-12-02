"""Is this lesson new? Exact fingerprint first, then word-shingle similarity."""
import hashlib

from . import config
from .textutil import jaccard, normalize, shingles


def fingerprint(text):
    words = sorted(set(normalize(text).split()))
    return hashlib.sha1(" ".join(words).encode()).hexdigest()[:16]


def find_duplicate(text, candidates):
    """candidates: iterable of dicts with id, text, fingerprint.

    Returns (memory, similarity) for the best match at or above the
    near-duplicate threshold, else (None, best_similarity).
    """
    fp = fingerprint(text)
    mine = shingles(text)
    best, best_sim = None, 0.0
    for m in candidates:
        if m.get("fingerprint") == fp:
            return m, 1.0
        sim = jaccard(mine, shingles(m["text"]))
        if sim > best_sim:
            best, best_sim = m, sim
    if best is not None and best_sim >= config.NEAR_DUPLICATE_JACCARD:
        return best, best_sim
    return None, best_sim


def repeat_factor(times_taught):
    """Credit multiplier for the n-th time the same thing is taught (n >= 1 means a repeat)."""
    return 1.0 / (1 + times_taught) ** 2
