"""Bozo asks visitors questions ("what is rain?").

He keeps one open question at a time (state["question"]). It is either one
of the simple things a robot stuck on Mars would wonder about, or, more often
once he knows a little, a word that came up in something he learned but that
he has no memory of yet ("a dog is a mammal" -> "what is a mammal?"). So the
more he learns, the more his questions come from his own memories.

Answering is ordinary teaching: the answer goes through the same pipeline,
safety filter, fact-check and fuel rules as any other lesson. It earns no
extra fuel; he is just happier (curiosity and loneliness drop).
"""
from .textutil import content_words, normalize

STARTERS = [
    ("rain", "what is rain?"), ("ocean", "what is an ocean?"), ("dog", "what is a dog?"),
    ("music", "what is music?"), ("tree", "what is a tree?"), ("bird", "what is a bird?"),
    ("snow", "what is snow?"), ("bread", "what is bread?"), ("cat", "what is a cat?"),
    ("river", "what is a river?"), ("moon", "what is the Moon?"), ("flower", "what is a flower?"),
    ("city", "what is a city?"), ("book", "what is a book?"), ("wind", "what is wind?"),
    ("sun", "what is the Sun?"), ("piano", "what is a piano?"), ("cloud", "what is a cloud?"),
    ("fish", "what is a fish?"), ("bicycle", "what is a bicycle?"), ("cheese", "what is cheese?"),
    ("grass", "what is grass?"), ("mountain", "what is a mountain?"), ("song", "what is a song?"),
    ("bee", "what is a bee?"), ("football", "what is football?"), ("coffee", "what is coffee?"),
]
LEADS = ["I keep wondering: ", "can someone tell me ", "I don't know this one: ", ""]
# words too vague to ask about
SKIP = set("kind type part lot way thing something someone place year day time big small old new red "
           "very good bad first last other same different large long short high low called".split())
VOWEL = "aeiou"


def ask_text(word):
    return "what is %s %s?" % ("an" if word[:1] in VOWEL else "a", word)


def _unknown(store, word):
    """True when he has no living memory about `word`."""
    return store.count_memories("topic=? AND forgotten_at IS NULL AND hidden=0 AND kind != 'puzzle'",
                                (normalize(word),)) == 0


def pick(store, rng, recent=()):
    """Choose a new question. Returns {"topic", "text"} or None."""
    recent = set(recent)
    # 1. words from things he learned that he knows nothing about yet
    rows = store.memories("forgotten_at IS NULL AND hidden=0 AND kind IN ('fact','correction') "
                          "AND verdict IN ('confirmed','partly')", order="RANDOM()", limit=12)
    if rows and rng.random() < 0.65:
        for m in rows:
            ws = [w for w in content_words(m["text"]) if w not in SKIP and len(w) > 3 and not w.isdigit()
                  and w != m["topic"] and w not in m["topic"].split()]
            rng.shuffle(ws)
            for w in ws:
                if w not in recent and _unknown(store, w):
                    return {"topic": w, "text": ask_text(w), "from": m["topic"]}
    # 2. the simple things he wonders about
    pool = [s for s in STARTERS if s[0] not in recent and _unknown(store, s[0])]
    if pool:
        topic, text = rng.choice(pool)
        return {"topic": topic, "text": text, "from": ""}
    return None


def answers(question, cls, text):
    """Does this lesson answer his open question?"""
    if not question or cls.get("kind") in ("question", "greeting", "joke"):
        return False
    q = normalize(question.get("topic", ""))
    if not q:
        return False
    subject = normalize(cls.get("topic") or "")
    if subject and (subject == q or q in subject.split()):
        return True
    # "Rain is ..." when the claim parser found nothing: check the opening words
    return q in content_words(text)[:3]


def phrase(question, rng):
    return rng.choice(LEADS) + question["text"]
