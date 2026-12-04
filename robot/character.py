"""His character sheet: a few fixed lines, plus lines he writes about himself.

The fixed lines were written by his maker and never change. Every night (from
his second week) he looks back over the last CHARACTER_WINDOW_DAYS days of
what he really did: how his waking time was shared between activities, what
he kept of the things people left him, whether he kept his promises, how
often people came by, how he looked after Pip. When a pattern is clear he
writes a line about himself ("loves rolling out into the dunes"). Each night
the evidence is still there, the line stays fresh. A line with no evidence for
CHARACTER_FORGET_NIGHTS nights is crossed out. Two lines that contradict each
other (an explorer and a homebody) are never both on the sheet.

Plain rules only. Words, not numbers: nothing here changes his needs, his
memories, fuel or progress.
"""
import time

from . import config

FIXED = ["an old entertainment robot, built to sing and tell jokes for people",
         "stranded on Mars, far from his people on Earth",
         "learning about Earth from whoever visits"]

AWAKE_SKIP = ("sleep",)


def _day(t):
    return time.strftime("%Y-%m-%d", time.localtime(t))


def observe(s, t, action, minutes):
    """Every step: minutes per activity per day (kept for the window only)."""
    days = s.setdefault("char_days", {})
    d = _day(t)
    row = days.setdefault(d, {})
    row[action] = row.get(action, 0) + minutes
    if len(days) > config.CHARACTER_WINDOW_DAYS + 2:
        for k in sorted(days)[:-(config.CHARACTER_WINDOW_DAYS + 1)]:
            del days[k]


def stats(robot, t):
    s, store = robot.s, robot.store
    since = t - config.CHARACTER_WINDOW_DAYS * 86400
    first = _day(since)
    mins = {}
    for d, row in (s.get("char_days") or {}).items():
        if d >= first:
            for a, m in row.items():
                mins[a] = mins.get(a, 0) + m
    awake = sum(m for a, m in mins.items() if a not in AWAKE_SKIP) or 1
    share = {a: m / awake for a, m in mins.items() if a not in AWAKE_SKIP}
    found = store.q("SELECT status FROM salvage WHERE found_at > ? AND status IN ('kept','left')", (since,))
    proms = [p for p in s.get("promises") or [] if p["at"] > since]
    visit_days = store.one("SELECT COUNT(DISTINCT day) AS n FROM visits WHERE day >= ?", (first,))["n"]
    lesson_days = store.one("SELECT COUNT(DISTINCT CAST(received_at / 86400 AS INT)) AS n FROM lessons "
                            "WHERE received_at > ?", (since,))["n"]
    return {
        "share": share, "found": len(found), "kept": sum(1 for f in found if f["status"] == "kept"),
        "promises_kept": sum(1 for p in proms if p["status"] in ("kept", "told", "untold")),
        "promises_dropped": sum(1 for p in proms if p["status"] == "dropped"),
        "visit_days": max(visit_days, lesson_days),
        "muddled": sum(1 for e in store.events_of("mood", since, 400) if "→ muddled" in e["text"]),
        "pip_cleaned": len([e for e in store.events_of("pet", since, 200) if e["text"].startswith("cleaned")]),
        "repairs": len(store.events_of("repair", since, 200)),
        "calls": len(store.events_of("call", since, 400)),
        "friend": (s.get("neighbour") or {}).get("friend", 0) if (s.get("neighbour") or {}).get("met") else 0,
        "argued": len([e for e in store.events_of("neighbour", since, 300) if " argued " in e["text"]]),
        "frostbots": len([e for e in store.events_of("frostbot", since, 100) if not e["text"].startswith("my frostbot is gone")]),
    }


# key: (group, line on the sheet, test). Within a group only one line can be on the sheet.
TRAITS = [
    ("explorer", "roam", "loves rolling out into the dunes", lambda x: x["share"].get("wander", 0) >= 0.10),
    ("homebody", "roam", "would rather stay near the warehouse than roam the dunes",
     lambda x: x["share"].get("wander", 0) < 0.04),
    ("sky", "sky", "keeps looking up at the sky for Earth", lambda x: x["share"].get("watch_sky", 0) >= 0.09),
    ("tinkerer", "tinker", "can't leave his old parts alone", lambda x: x["share"].get("tinker", 0) >= 0.22),
    ("artist", "draw", "draws whenever he has a spare moment", lambda x: x["share"].get("draw", 0) >= 0.09),
    ("reader", "read", "reads Wikipedia for fun when he's bored", lambda x: x["share"].get("browse", 0) >= 0.06),
    ("regular", "cafe", "is a regular at Tim Bolts", lambda x: x["share"].get("cafe", 0) >= 0.025),
    ("thinker", "think", "goes over his memories again and again", lambda x: x["share"].get("ponder", 0) >= 0.09),
    ("sunbather", "sun", "likes to sit in the sun by his solar panel", lambda x: x["share"].get("recharge", 0) >= 0.40),
    ("hoarder", "keep", "keeps almost everything people leave him",
     lambda x: x["found"] >= 5 and x["kept"] / x["found"] >= 0.6),
    ("picky", "keep", "is picky about what goes on his shelf",
     lambda x: x["found"] >= 5 and x["kept"] / x["found"] <= 0.25),
    ("promises", "promise", "keeps his promises", lambda x: x["promises_kept"] >= 2 and not x["promises_dropped"]),
    ("forgetful", "promise", "means well, but doesn't always get round to things",
     lambda x: x["promises_dropped"] >= 2),
    ("company", "company", "is used to having visitors most days", lambda x: x["visit_days"] >= 10),
    ("alone", "company", "is used to long quiet days on his own", lambda x: x["visit_days"] <= 3),
    ("muddled", "muddle", "gets muddled easily, then sorts himself out", lambda x: x["muddled"] >= 5),
    ("pip", "pip", "looks after %s" % config.PET_NAME, lambda x: x["pip_cleaned"] >= 3),
    ("fixer", "fix", "patches himself up whenever he finds a spare part", lambda x: x["repairs"] >= 4),
    ("caller", "call", "says hello to Earth almost every day", lambda x: x["calls"] >= 12),
    ("gardener", "garden", "potters about in his greenhouse", lambda x: x["share"].get("garden", 0) >= 0.03),
    ("neighbourly", "neighbour", "is good friends with %s over the ridge" % config.NEIGHBOUR_NAME,
     lambda x: x["friend"] >= 65),
    ("squabbler", "neighbour", "argues with %s, then always makes up" % config.NEIGHBOUR_NAME,
     lambda x: x["argued"] >= 3 and x["friend"] < 65),
    ("frosty", "frost", "can't resist building a frostbot on a frosty morning", lambda x: x["frostbots"] >= 3),
]


def review(robot, t):
    """Nightly. Returns (keys of new lines, crossed-out lines)."""
    s = robot.s
    sheet = s.setdefault("character", [])
    if t - s.get("born_at", t) < config.CHARACTER_MIN_DAYS * 86400:
        return [], []
    x = stats(robot, t)
    have = {c["key"]: c for c in sheet}
    added, dropped = [], []
    from .mars import sols_between
    sol = sols_between(s.get("born_at", t), t) + 1
    holds = []
    for key, group, line, test in TRAITS:
        try:
            ok = bool(test(x))
        except ZeroDivisionError:
            ok = False
        if ok:
            holds.append((key, group, line))
    for key, group, line in holds:      # first refresh every line that still holds tonight ...
        if key in have:
            have[key]["last"], have[key]["last_sol"] = t, sol
    for key, group, line in holds:      # ... then add new ones
        if key in have:
            continue
        rival = next((c for c in sheet if c["group"] == group), None)
        if rival:          # the new pattern replaces the old one it contradicts
            sheet.remove(rival)
            dropped.append(rival["line"])
        if len(sheet) >= config.CHARACTER_MAX_LINES:
            oldest = min(sheet, key=lambda c: c["last"])
            if oldest["last"] >= t:
                continue   # every line on the sheet is still true tonight: the new one waits for room
            sheet.remove(oldest)
            dropped.append(oldest["line"])
        c = {"key": key, "group": group, "line": line, "since": t, "sol": sol, "last": t, "last_sol": sol}
        sheet.append(c)
        have[key] = c
        added.append(key)
    for c in list(sheet):
        if t - c["last"] > config.CHARACTER_FORGET_NIGHTS * 86400:
            sheet.remove(c)
            dropped.append(c["line"])
    for key in added:
        robot.store.event(t, "character", "I wrote something new about myself: I %s." % ME[key])
    for line in dropped:
        robot.store.event(t, "character", "I crossed out a line about myself: \"%s\". it isn't true any more." % line)
    return added, dropped


ME = {   # how he says each line himself
    "explorer": "love rolling out into the dunes", "homebody": "would rather stay near the warehouse than roam the dunes",
    "sky": "keep looking up at the sky for Earth", "tinkerer": "can't leave my old parts alone",
    "artist": "draw whenever I have a spare moment", "reader": "read Wikipedia for fun when I'm bored",
    "regular": "am a regular at Tim Bolts",
    "thinker": "go over my memories again and again", "sunbather": "like to sit in the sun by my solar panel",
    "hoarder": "keep almost everything people leave me", "picky": "am picky about what goes on my shelf",
    "promises": "keep my promises", "forgetful": "mean well, but don't always get round to things",
    "company": "am used to having visitors most days", "alone": "am used to long quiet days on my own",
    "muddled": "get muddled easily, then sort myself out", "pip": "look after %s" % config.PET_NAME,
    "fixer": "patch myself up whenever I find a spare part", "caller": "say hello to Earth almost every day",
    "gardener": "potter about in my greenhouse", "neighbourly": "am good friends with %s over the ridge" % config.NEIGHBOUR_NAME,
    "squabbler": "argue with %s, then always make up" % config.NEIGHBOUR_NAME,
    "frosty": "can't resist building a frostbot on a frosty morning",
}


def public(s):
    return {"fixed": FIXED,
            "own": [{"line": c["line"], "sol": c["sol"], "last_sol": c["last_sol"], "since": c["since"],
                     "last": c["last"]} for c in sorted(s.get("character") or [], key=lambda c: c["since"])]}
