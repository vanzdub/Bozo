"""What he believes about his world, and how sure he is (0 to 1). Plain rules, no model.

He starts knowing nothing, so every belief starts at 0.5 ("no idea yet"). Each
night he looks at what really happened lately (visitors, lessons that checked
out or didn't, his worn body, dust storms, things he forgot) and moves each
sureness part of the way (BELIEF_STEP) toward what that evidence says. When the
word for how sure he is changes, he says so in the log ("I'm starting to think
people who visit me are kind: visitors came on 6 of the last 14 days").

Beliefs are words only. They never change his needs, memories, fuel or the hidden
progress toward home, and none of them is about getting home.
"""
import time

from . import config

# key, what he believes (his own words)
BELIEFS = [
    ("kind", "people who visit me are kind"),
    ("true", "what visitors teach me is usually true"),
    ("body", "my old body will keep going"),
    ("gentle", "Mars can be a gentle place"),
    ("remember", "I can hold on to what I learn"),
]
TEXT = dict(BELIEFS)
WORDS = [(0.2, "doubts it"), (0.4, "not so sure"), (0.6, "half believes it"), (0.8, "fairly sure"),
         (1.01, "very sure")]
DAY = 86400


def word(sure):
    for top, w in WORDS:
        if sure < top:
            return w
    return WORDS[-1][1]


def _clamp(v):
    return max(0.05, min(0.95, v))


def _day(ts):
    return time.strftime("%Y-%m-%d", time.localtime(ts))


def _plural(n, one, many=None):
    return "%d %s" % (n, one if n == 1 else (many or one + "s"))


# ------------------------------------------------------------------ evidence (target, why) or (None, why)
def _kind(robot, t):
    rows = robot.store.q("SELECT received_at, status FROM lessons WHERE received_at > ? AND received_at <= ?",
                         (t - 14 * DAY, t))
    good = [r for r in rows if r["status"] != "rejected"]
    rude = len(rows) - len(good)
    days = min(14, len({_day(r["received_at"]) for r in good}))
    gifts = sum(1 for w in robot.s.get("wants") or [] if w.get("status") == "granted" and w.get("done_at", 0) > t - 30 * DAY)
    finds = robot.store.one("SELECT COUNT(*) AS n FROM salvage WHERE status IN ('kept','left') AND found_at > ?",
                            (t - 14 * DAY,))["n"]
    target = 0.2 + 0.55 * min(1.0, days / 7.0) + min(0.15, 0.05 * (gifts + finds)) - 0.35 * rude / (len(rows) + 1)
    if not days:
        why = "nobody has visited me for two weeks"
    elif rude > len(good):
        why = "some visitors said things I had to throw away"
    else:
        why = "visitors came on %d of the last 14 days" % days
        if gifts + finds:
            why += " and left me %s" % _plural(gifts + finds, "present")
    return _clamp(target), why


def _true(robot, t):
    rows = robot.store.q("SELECT verdict FROM lessons WHERE received_at > ? AND received_at <= ? AND verdict IN "
                         "('confirmed','partly','contradicted')", (t - 30 * DAY, t))
    n = len(rows)
    if n < config.BELIEF_MIN_LESSONS:
        return None, "I haven't checked enough lessons lately to tell"
    ok = sum(1 for r in rows if r["verdict"] == "confirmed")
    part = sum(1 for r in rows if r["verdict"] == "partly")
    return _clamp((ok + 0.5 * part) / n), "%d of the last %s I looked up turned out true" % (ok, _plural(n, "lesson"))


def _body(robot, t):
    s = robot.s
    wear, parts = s.get("wear", 0), s.get("parts", 0)
    target = 0.95 - wear / 100.0 * 0.85 + 0.05 * min(parts, 2)
    if wear < 30:
        why = "my joints feel fine" + (" and I have %s" % _plural(parts, "spare part") if parts else "")
    elif parts:
        why = "I'm a bit worn, but I have %s" % _plural(parts, "spare part")
    else:
        why = "I'm wearing out and I have no spare parts"
    return _clamp(target), why


def _gentle(robot, t):
    storms = [x for x in robot.s.get("storm_starts") or [] if x > t - 14 * DAY]
    now = robot.storm_strength(t)
    target = 0.85 - 0.18 * len(storms) - 0.3 * now
    if now:
        why = "there's a dust storm right now"
    elif storms:
        why = "%s came through in the last two weeks" % _plural(len(storms), "dust storm")
    else:
        why = "no dust storms for two weeks"
    return _clamp(target), why


def _remember(robot, t):
    st = robot.store
    lost = st.count_memories("forgotten_at > ? AND kind NOT IN ('puzzle','dream','belief')", (t - 30 * DAY,))
    kept = st.count_memories("forgotten_at IS NULL AND hidden=0 AND kind NOT IN ('puzzle','dream','belief')")
    if lost + kept < config.BELIEF_MIN_LESSONS:
        return None, "I don't know enough things yet to tell"
    return _clamp(kept / float(lost + kept)), "I forgot %s this month and still remember %d" % (
        _plural(lost, "thing"), kept)


EVIDENCE = {"kind": _kind, "true": _true, "body": _body, "gentle": _gentle, "remember": _remember}


# ------------------------------------------------------------------ nightly review
def fresh():
    return {k: {"sure": 0.5, "why": "I don't know yet", "at": 0, "hist": [], "said": word(0.5)} for k, _ in BELIEFS}


def review(robot, t):
    """Nightly: move each belief toward what really happened. Returns the lines he says about changes."""
    s = robot.s
    bel = s.setdefault("beliefs", fresh())
    for k, v in fresh().items():
        bel.setdefault(k, v)
    if t - s.get("born_at", t) < config.BELIEF_MIN_AGE_DAYS * DAY:
        return []
    lines = []
    for k, text in BELIEFS:
        b = bel[k]
        target, why = EVIDENCE[k](robot, t)
        before = b["sure"]
        if target is not None:
            b["sure"] = round(before + (target - before) * config.BELIEF_STEP, 2)
        b["why"] = why
        b["hist"] = (b.get("hist") or [])[-(config.BELIEF_HISTORY - 1):] + [b["sure"]]
        said = b.setdefault("said", word(before))   # the last word he said out loud about it
        nudge = config.BELIEF_SAY_MARGIN if b["sure"] < before else -config.BELIEF_SAY_MARGIN
        if word(b["sure"]) != said and word(b["sure"] + nudge) != said:   # clearly past the line, no flip-flopping
            b["at"], b["said"] = t, word(b["sure"])
            if b["sure"] > before:
                start = {"very sure": "I'm now very sure that", "fairly sure": "I'm starting to think"}.get(
                    word(b["sure"]), "I'm less doubtful that")
                line = "%s %s, because %s." % (start, text, why)
            else:
                line = "I'm less sure that %s now, because %s." % (text, why)
            robot.store.event(t, "belief", line)
            lines.append(line)
    return lines


def public(s):
    bel = s.get("beliefs") or fresh()
    out = []
    for k, text in BELIEFS:
        b = bel.get(k) or fresh()[k]
        out.append({"key": k, "text": text, "sure": b["sure"], "words": word(b["sure"]), "why": b.get("why", ""),
                    "hist": list(b.get("hist") or [])[-config.BELIEF_HISTORY:], "changed_at": b.get("at", 0)})
    return out
