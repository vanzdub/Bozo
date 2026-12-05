"""Read-only views for the website's explore modules (2026-12-05):
search his memories, a map of how his memories connect, and his question board.

Nothing here changes him: no needs, memories, fuel or progress. Visitor search
text is untrusted: it is cleaned, length-limited and only ever used as a bound
SQL parameter, never as a query or an instruction.
"""
from . import questions
from .engine import rack_state, strength
from .textutil import clean_text, content_words, roots

MAX_Q = 60
STOP = set("is are was were the a an of and or to in on at for with by from that this it as be has have had "
           "not but they them their its his her he she you your our we i me my".split())


def _terms(q):
    q = clean_text(q or "", MAX_Q).lower()
    ws = [w for w in content_words(q) if w not in STOP]
    return q, ws[:5]


def search(store, q, now, limit=30):
    """Lessons, memories and diary lines that mention the visitor's words."""
    q, terms = _terms(q)
    if not terms:
        return {"q": q, "results": []}
    like = ["%" + t.replace("%", "").replace("_", "") + "%" for t in terms]
    out = []

    def where(cols):
        # every term must appear in one of the columns
        parts = ["(" + " OR ".join("lower(%s) LIKE ?" % c for c in cols) + ")" for _ in like]
        args = [a for a in like for _ in cols]
        return " AND ".join(parts), args

    w, a = where(["text", "topic"])
    for m in store.memories("hidden=0 AND superseded_by IS NULL AND " + w, a, order="id DESC", limit=limit):
        st = rack_state(m, now)
        out.append({"type": "dream" if m["kind"] == "dream" else "memory", "id": m["id"], "text": m["text"],
                    "topic": m["topic"], "verdict": m["verdict"], "kind": m["kind"],
                    "by": m.get("teacher_name") or ("Bozo" if m["kind"] in ("dream", "belief") else "a visitor"),
                    "at": m.get("racked_at") or m.get("created_at"), "state": st,
                    "forgotten": bool(m.get("forgotten_at")),
                    "racked": bool(m.get("racked_at"))})
    seen = {r["text"] for r in out}
    w, a = where(["text"])
    for l in store.q("SELECT id, text, name, status, received_at FROM lessons WHERE hidden=0 AND "
                     "status NOT IN ('rejected') AND " + w + " ORDER BY id DESC LIMIT ?", tuple(a) + (limit,)):
        if l["text"] in seen:
            continue
        out.append({"type": "lesson", "id": l["id"], "text": l["text"], "by": l["name"] or "a visitor",
                    "verdict": l["status"], "at": l["received_at"]})
    for d in store.q("SELECT id, ts, sol, text FROM diary WHERE " + w + " ORDER BY id DESC LIMIT ?",
                     tuple(a) + (10,)):
        out.append({"type": "diary", "id": d["id"], "text": d["text"], "sol": d["sol"], "at": d["ts"]})
    out.sort(key=lambda r: -(r.get("at") or 0))
    return {"q": q, "results": out[:limit]}


def memory_map(store, now, limit=240):
    """His memories as stars, with a line between two that share an idea."""
    rows = store.memories("hidden=0 AND superseded_by IS NULL AND forgotten_at IS NULL AND "
                          "kind != 'puzzle'",
                          order="id DESC", limit=limit)
    nodes, keys = [], []
    for m in rows:
        ks = set(roots(m["text"])) | set(roots(m["topic"] or ""))
        ks = {k for k in ks if len(k) > 2 and k not in STOP}
        keys.append(ks)
        nodes.append({"id": m["id"], "topic": (m["topic"] or "")[:40], "text": m["text"][:160], "kind": m["kind"],
                      "verdict": m["verdict"], "strength": round(strength(m, now), 2),
                      "at": m.get("racked_at") or m.get("created_at"),
                      "by": m.get("teacher_name") or ("Bozo" if m["kind"] in ("dream", "belief") else "a visitor")})
    edges = []
    for i in range(len(nodes)):
        best = []
        for j in range(i + 1, len(nodes)):
            shared = keys[i] & keys[j]
            if shared:
                best.append((len(shared), j, sorted(shared)[:2]))
        best.sort(reverse=True)
        for n, j, why in best[:3]:
            edges.append({"a": nodes[i]["id"], "b": nodes[j]["id"], "w": n, "why": why})
    return {"nodes": nodes, "edges": edges[:600]}


def board(robot, store, now):
    """His question board: what he is asking now, what he still wonders, and what visitors answered."""
    s = robot.s
    cur = s.get("question") or None
    still = []
    for topic in reversed(s.get("asked") or []):
        if topic in [x["topic"] for x in still] or (cur and topic == cur.get("topic")):
            continue
        if questions._unknown(store, topic):
            still.append({"topic": topic, "text": questions.ask_text(topic)})
        if len(still) >= 12:
            break
    answered = [{"at": e["ts"], "text": e["text"]} for e in store.events_of("answered", now - 60 * 86400, 12)]
    return {"now": {"topic": cur["topic"], "text": cur["text"], "at": cur.get("at")} if cur else None,
            "wondering": still, "answered": answered}
