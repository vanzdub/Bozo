"""Familiar faces: visitors who keep coming back.

A visit counts on any day a visitor *does* something (teaches, chats or leaves
something), keyed only by the same salted hash that already counts their
lessons (no new personal data, no IPs). A typed name never proves who someone
is: two people can type the same name, and one person can type any name.
Familiarity comes from the hash alone.

  FAMILIAR_DAYS days  -> a familiar face: four more things to leave him, and
                         up to FAMILIAR_SALVAGE_PER_DAY a day
  OLD_FRIEND_DAYS     -> an old friend: also a place by his charging dock

The "about you" page shows a visitor what he remembers about *them*, and only
to them (their own hash). Nothing here earns fuel or changes his needs.
"""
from . import config

LEVELS = ("new", "familiar", "old friend")
WORDS = {"new": "a new face", "familiar": "a familiar face", "old friend": "an old friend"}


def record(store, who, day):
    """Note that this visitor did something today. Returns (level before, level now)."""
    if not who:
        return "new", "new"
    before = level(store, who)
    store.x("INSERT OR IGNORE INTO visits (hash, day) VALUES (?,?)", (who, day))
    return before, level(store, who)


def note(robot, who, t):
    """record() for a visitor who just did something; he notices when someone becomes familiar."""
    from .engine import day_key
    before, now_ = record(robot.store, who, day_key(t))
    if rank(now_) > rank(before):
        robot.store.event(t, "face", "someone I know is back: %s now." % WORDS[now_])
    return now_


def days(store, who):
    return store.one("SELECT COUNT(*) AS n FROM visits WHERE hash=?", (who,))["n"] if who else 0


def level(store, who):
    n = days(store, who)
    return "old friend" if n >= config.OLD_FRIEND_DAYS else "familiar" if n >= config.FAMILIAR_DAYS else "new"


def rank(lv):
    return LEVELS.index(lv) if lv in LEVELS else 0


def visit_days_since(store, day):
    """How many different days anyone did something, since `day` (for his character sheet)."""
    return store.one("SELECT COUNT(DISTINCT day) AS n FROM visits WHERE day >= ?", (day,))["n"]


def about(robot, who, now):
    """What he remembers about one visitor, for that visitor only."""
    from . import promises, salvage
    store = robot.store
    n = days(store, who)
    lv = level(store, who)
    first = store.one("SELECT MIN(day) AS d FROM visits WHERE hash=?", (who,))["d"] if who else None
    lessons = store.q("SELECT text, status, received_at, topic FROM lessons WHERE contributor=? AND hidden=0 "
                      "AND status != 'rejected' ORDER BY id DESC LIMIT 12", (who,))
    taught = store.one("SELECT COUNT(*) AS n FROM lessons WHERE contributor=? AND hidden=0 AND status != 'rejected'",
                       (who,))["n"]
    left = store.q("SELECT * FROM salvage WHERE contributor=? ORDER BY id DESC LIMIT 8", (who,))
    word = {"waiting": "still waiting to be found", "kept": "he found it and kept it", "left": "he found it and left it",
            "lost": "the sand covered it"}
    things = [{"thing": salvage.OBJECTS.get(r["kind"], r["kind"]), "place": salvage.PLACES.get(r["place"], ("?",))[0],
               "status": r["status"], "status_text": word.get(r["status"], r["status"]), "note": r["note"] or "",
               "at": r["left_at"]} for r in left]
    mine = promises.mine(robot.s, who)
    lines = []
    if n == 0:
        lines.append("I don't think we've met. teach me something, or say hello in the chat!")
    else:
        lines.append("you've come by on %d different day%s. that makes you %s." % (n, "" if n == 1 else "s", WORDS[lv]))
        topics = list(dict.fromkeys(l["topic"] for l in lessons if l.get("topic")))[:3]
        if topics:
            lines.append("you taught me about %s." % _list(topics))
        kept = [t for t in things if t["status"] == "kept"]
        if kept:
            lines.append("I keep %s you left me on my shelf." % kept[0]["thing"])
        if any(p["status"] == "open" for p in mine):
            lines.append("I still owe you a look-up. I haven't forgotten.")
        if lv == "new":
            lines.append("come back on %d more day%s and I'll know you as a familiar face." % (
                config.FAMILIAR_DAYS - n, "" if config.FAMILIAR_DAYS - n == 1 else "s"))
        elif lv == "familiar":
            lines.append("I know you a little now, so you can leave me more kinds of things.")
        else:
            lines.append("you're an old friend. you can leave things right by my charging dock.")
    return {"level": lv, "level_text": WORDS[lv], "days": n, "first_day": first, "taught": taught,
            "lessons": [{"text": l["text"], "status": l["status"], "at": l["received_at"]} for l in lessons],
            "things": things, "promises": mine, "says": lines,
            "next_level_at": config.FAMILIAR_DAYS if lv == "new" else config.OLD_FRIEND_DAYS if lv == "familiar" else None}


def _list(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]
