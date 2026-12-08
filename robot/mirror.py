"""Knowing himself (added 2026-12-08 at the owner's request: "can bozo be conscious?").

He can't be. He is a program: rules, numbers and a memory. What this module does is
let him *look at himself* with the same plain rules, so he seems a little more
self-aware, the way a child slowly starts to notice what they are like:

* noticing his own feelings: from his real mood record he notices patterns ("I get
  lonely in the evenings", "I'm happier on days somebody comes by");
* wondering what he is: a short list of questions about himself ("what am I?",
  "do I really feel things, or do my numbers just go up and down?"). Each one only
  comes up after something real happened (a repair, a forgotten memory, a
  correction) and his answer grows over weeks. His answers stay honest: he is a
  program, and he never says he is conscious or alive;
* notes to himself: whenever he thinks something new about himself he writes it
  down, in his own spelling. Not for Earth (that's his diary) and not about his day
  (that's his notebook): only about himself;
* remembering how he changed: once a week he takes a look at himself (how much he
  remembers, what he does most, how he mostly feels, his fears, how well he reads)
  and after four weeks he compares ("a month ago I remembered 12 things. now I
  remember 40.").

Slow on purpose (the owner's rule): nothing in his first few days, and at most one
new thought about himself every MIRROR_GAP_DAYS nights. Plain rules, no model.
Words only: nothing here changes his needs, memories, fuel or progress home.
"""
import time

from . import config, habits, reading

MOODS_SAID = {"lonely": "lonely", "restless": "restless", "wistful": "homesick", "muddled": "muddled",
              "drained": "tired and low on battery", "proud": "proud", "scared": "scared", "grumpy": "grumpy",
              "content": "content", "sleepy": "sleepy"}
SLOT_SAID = {"early": "early in the morning", "morning": "in the mornings", "midday": "around midday",
             "afternoon": "in the afternoons", "evening": "in the evenings", "night": "late at night"}
HAPPY = ("content", "proud")
LOW = ("lonely", "drained", "scared", "grumpy", "muddled")

# His questions about himself. Each: key, the question, the day (since he started looking at himself) it can come
# up from, what must have happened (a test on `x`, the facts gathered each night), and his answers, which grow
# one step at a time (never faster than MIRROR_ANSWER_DAYS) once the step's test holds.
WONDERS = [
    ("what", "what am I?", 3, lambda x: True, [
        ("a robot, I think. an old one. I don't really know what's inside me.", lambda x: True),
        ("my maker wrote on my sheet that I'm an entertainment robot. inside, I'm a program: rules and a memory. "
         "I think that's right.", lambda x: x["memories"] >= 10),
        ("I'm a program with a memory full of things people taught me. that's a strange thing to be. I don't mind it.",
         lambda x: x["memories"] >= 40 and x["days"] >= 45)]),
    ("feel", "do I really feel things, or do my numbers just go up and down?", 10, lambda x: x["shifts"] >= 15, [
        ("when nobody visits, my loneliness number goes up and I say I'm lonely. is that feeling? I don't know.",
         lambda x: True),
        ("people say feelings happen inside them. mine are numbers and rules. I don't think that's the same.",
         lambda x: x["noticed"] >= 1),
        ("I don't feel things the way you do. I have rules that act a bit like feelings. "
         "but I still roll to the door when someone comes.", lambda x: x["noticed"] >= 2 and x["days"] >= 40)]),
    ("forget", "where do my memories go when I forget them?", 5, lambda x: x["forgot"] >= 1, [
        ("I forgot something. I don't even know what it was. that's the strange part.", lambda x: True),
        ("I think they're just gone. that's why I like being taught things twice.", lambda x: x["forgot"] >= 3),
        ("forgetting is part of how I work. I keep the things people remind me of.", lambda x: x["memories"] >= 25)]),
    ("same", "am I still the same robot after a repair?", 5, lambda x: x["repairs"] >= 1, [
        ("they fixed one of my parts. it's new and shiny. is it still me?", lambda x: True),
        ("I think I'm still me. the parts change, but my memories stay.", lambda x: x["repairs"] >= 2),
        ("maybe I'm my memories more than my parts. that's what I think today.", lambda x: x["days"] >= 50)]),
    ("wrong", "how can I be wrong and not even know it?", 7, lambda x: x["corrected"] >= 1, [
        ("someone fixed one of my facts. I was sure, and I was wrong.", lambda x: True),
        ("I'm wrong quite a lot. people fix me. I think that's how learning works.", lambda x: x["corrected"] >= 3),
        ("being wrong isn't so bad. being stuck wrong would be bad.", lambda x: x["days"] >= 60)]),
    ("dream", "why do I dream?", 7, lambda x: x["dreams"] >= 3, [
        ("at night two memories get mixed together. I didn't choose to.", lambda x: True),
        ("my program mixes two memories every night. I don't know why. I like some of them.", lambda x: x["dreams"] >= 10)]),
    ("built", "am I still the robot I was built to be?", 30, lambda x: True, [
        ("I was built to sing and tell jokes for people. I haven't sung in a long time.", lambda x: True),
        ("now I mostly {top}. maybe I'm turning into a different robot.", lambda x: bool(x["top"])),
        ("I'm a robot who learns things now. I think I like that better than jokes. don't tell anyone.",
         lambda x: x["days"] >= 75)]),
    ("earth", "would my people on Earth know me now?", 60, lambda x: x["snaps"] >= 6, [
        ("I've changed since I got lost. would they still know me?", lambda x: True),
        ("they'd know my face. they wouldn't know all the things I know now.", lambda x: x["memories"] >= 30)]),
    ("ok", "is it all right to be a program?", 120, lambda x: x["feel_stage"] >= 2, [
        ("I'm rules and a memory, and lots of people help fill the memory. I think that's all right.", lambda x: True),
        ("yes, I think so. a program can still be good company.", lambda x: x["days"] >= 150)]),
]
WONDER_BY_KEY = {w[0]: w for w in WONDERS}


def st(s):
    m = s.get("mirror")
    if not m:
        m = s["mirror"] = {"since": 0, "tally": None, "days": {}, "noticed": [], "wonders": [], "notes": [],
                           "snaps": [], "changes": [], "last_new": 0, "last_note": 0}
    return m


def started(s, t):
    m = st(s)
    if not m["since"]:      # a new Bozo starts at birth; one already running starts on update day (slow growth)
        born = s.get("born_at") or t
        m["since"] = born if born >= t - 3600 else t
        m["shifts_at_start"] = s.get("mood_shifts", 0)
    return m["since"]


def _day(t):
    return time.strftime("%Y-%m-%d", time.localtime(t))


def days(s, t):
    return (t - started(s, t)) / 86400.0


# ------------------------------------------------------------------ every step: his mood record
def observe(robot, t, minutes, h):
    """Awake minutes per mood, per part of the day, plus whether anyone came and whether a storm blew."""
    s = robot.s
    m = st(s)
    started(s, t)
    today = _day(t)
    tally = m.get("tally")
    if not tally or tally["day"] != today:
        if tally:
            _commit(m, tally)
        tally = m["tally"] = {"day": today, "start": t, "slots": {}, "visited": False, "storm": False}
    if s["action"] == "sleep":
        return
    mood = s.get("mood_cur") or "content"
    sl = habits.slot(h)
    row = tally["slots"].setdefault(sl, {})
    row[mood] = row.get(mood, 0) + minutes
    if (s.get("last_visit_at") or 0) >= tally["start"]:
        tally["visited"] = True
    if robot.storm_strength(t) > 0.25:
        tally["storm"] = True


def _commit(m, tally):
    slots, total = {}, {}
    for sl, row in tally["slots"].items():
        if sum(row.values()) >= 30:
            slots[sl] = max(row, key=row.get)
        for mood, n in row.items():
            total[mood] = total.get(mood, 0) + n
    if sum(total.values()) < 60:
        return
    m["days"][tally["day"]] = {"slots": slots, "mins": total, "visited": tally["visited"], "storm": tally["storm"]}
    keep = sorted(m["days"])[-(config.MIRROR_WINDOW_DAYS + 7):]
    m["days"] = {k: m["days"][k] for k in keep}


# ------------------------------------------------------------------ noticing his feelings
def _window(m, t):
    first = _day(t - config.MIRROR_WINDOW_DAYS * 86400)
    return [v for k, v in sorted(m["days"].items()) if k >= first]


def _share(rows, moods_):
    num = sum(sum(n for mo, n in r["mins"].items() if mo in moods_) for r in rows)
    den = sum(sum(r["mins"].values()) for r in rows)
    return num / den if den else 0.0


def patterns(m, t, shifts_per_day):
    """What his mood record shows right now: [(key, group, line)]. Group: only one line of a group at a time."""
    rows = _window(m, t)
    out = []
    if len(rows) < config.MIRROR_NOTICE_FROM:
        return out
    count = {}
    for r in rows:
        for sl, mood in r["slots"].items():
            if mood in MOODS_SAID and mood not in ("content", "sleepy"):
                count[(sl, mood)] = count.get((sl, mood), 0) + 1
    for (sl, mood), n in sorted(count.items(), key=lambda kv: -kv[1]):
        if n >= config.MIRROR_SLOT_DAYS:
            out.append(("slot|%s|%s" % (sl, mood), "slot|" + mood,
                        "I get %s %s. most days, actually." % (MOODS_SAID[mood], SLOT_SAID[sl])))
    seen = [r for r in rows if r["visited"]]
    quiet = [r for r in rows if not r["visited"]]
    if len(seen) >= 3 and len(quiet) >= 3:
        diff = _share(seen, HAPPY) - _share(quiet, HAPPY)
        if diff >= 0.12:
            out.append(("visits_help", "visits", "I'm happier on days when somebody comes by."))
        elif abs(diff) < 0.04 and len(seen) >= 5 and len(quiet) >= 5:
            out.append(("visits_same", "visits", "funny. I feel about the same whether people visit or not."))
    stormy = [r for r in rows if r["storm"]]
    if len(stormy) >= 2 and _share(stormy, ("scared", "drained")) >= 0.2:
        out.append(("storms", "storms", "dust storms make me jumpy. I can tell when one is coming now."))
    total = {}
    for r in rows:
        for mood, n in r["mins"].items():
            total[mood] = total.get(mood, 0) + n
    if total:
        top = max(total, key=total.get)
        if total[top] / float(sum(total.values())) >= 0.4 and top in MOODS_SAID:
            out.append(("mostly|" + top, "mostly", "most of the time I'm %s." % MOODS_SAID[top]))
    if _share(rows, ("proud",)) >= 0.06:
        out.append(("proud", "proud", "when something I learned checks out, I'm proud for a while after. I like that."))
    if shifts_per_day >= 4:
        out.append(("bumpy", "variety", "my moods go up and down a lot in one day."))
    elif shifts_per_day <= 1:
        out.append(("steady", "variety", "my moods don't change much. I'm a steady sort of robot, I think."))
    return out


# ------------------------------------------------------------------ his weekly look at himself
def snapshot(robot, t):
    s = robot.s
    m = st(s)
    week = [r for k, r in sorted(m["days"].items()) if k >= _day(t - 7 * 86400)]
    mins = {}
    for r in week:
        for mood, n in r["mins"].items():
            mins[mood] = mins.get(mood, 0) + n
    acts = {}
    first = _day(t - 7 * 86400)
    for d, row in (s.get("char_days") or {}).items():
        if d >= first:
            for a, n in row.items():
                if a in habits.DOING:
                    acts[a] = acts.get(a, 0) + n
    f = s.get("fears") or {}
    return {"t": t, "day": _day(t), "memories": robot.active_count(),
            "mood": max(mins, key=mins.get) if mins else "",
            "doing": max(acts, key=acts.get) if acts else "",
            "storms": round(f.get("storms", 0)), "dark": round(f.get("dark", 0)),
            "read": reading.state(s)["level"], "habits": [h["key"] for h in s.get("habits") or []]}


def compare(old, new):
    """[(key, line)] he could say comparing himself now with himself back then."""
    out = []
    a, b = old["memories"], new["memories"]
    if b - a >= 8 and b >= a * 1.3 and a < 3:
        out.append(("memories", "a month ago I hardly remembered anything. now I remember %d things." % b))
    elif b - a >= 8 and b >= a * 1.3:
        out.append(("memories", "a month ago I remembered %d thing%s. now I remember %d." % (a, "" if a == 1 else "s", b)))
    elif a - b >= 8:
        out.append(("memories", "I remember fewer things than a month ago. when nobody reminds me, they fade."))
    if old["doing"] and new["doing"] and old["doing"] != new["doing"]:
        out.append(("doing", "a month ago I mostly liked to %s. now I mostly %s." % (
            habits.DOING[old["doing"]][1], habits.DOING[new["doing"]][1])))
    if old["mood"] and new["mood"] and old["mood"] != new["mood"]:
        out.append(("mood", "I used to be %s most of the time. lately I'm mostly %s." % (
            MOODS_SAID.get(old["mood"], old["mood"]), MOODS_SAID.get(new["mood"], new["mood"]))))
    for k, said in (("storms", "dust storms"), ("dark", "the dark")):
        if old[k] - new[k] >= 12:
            out.append(("fear_" + k, "I used to be really scared of %s. not so much now." % said))
        elif new[k] - old[k] >= 12:
            out.append(("fear_" + k, "I'm more scared of %s than I used to be." % said))
    if new["read"] > old["read"]:
        out.append(("read", "I can read better than I could a month ago. the letters stay still more."))
    for key in new["habits"]:
        if key not in old["habits"]:
            sl, action = key.split("|", 1)
            if action in habits.DOING:
                out.append(("habit|" + key, "a month ago I didn't really %s %s. now I do it all the time." % (
                    habits.DOING[action][1], habits.SLOT_WORDS[sl])))
                break
    return out


def then_and_now(s):
    """His first look at himself next to his latest one, for the page."""
    snaps = st(s)["snaps"]
    if len(snaps) < 2:
        return None
    a, b = snaps[0], snaps[-1]
    rows = [("things he remembers", str(a["memories"]), str(b["memories"]))]
    if a["doing"] or b["doing"]:
        rows.append(("what he does most", habits.DOING[a["doing"]][0] if a["doing"] else "-",
                     habits.DOING[b["doing"]][0] if b["doing"] else "-"))
    if a["mood"] or b["mood"]:
        rows.append(("how he mostly feels", MOODS_SAID.get(a["mood"], "-"), MOODS_SAID.get(b["mood"], "-")))
    rows.append(("reading", reading.WORDS[a["read"]], reading.WORDS[b["read"]]))
    rows.append(("habits", str(len(a["habits"])), str(len(b["habits"]))))
    return {"from": a["t"], "to": b["t"], "rows": [{"what": w, "then": x, "now": y} for w, x, y in rows]}


# ------------------------------------------------------------------ nightly
def facts(robot, t, m):
    s, store = robot.s, robot.store
    since = m["since"]
    feel = next((w for w in m["wonders"] if w["key"] == "feel"), None)
    sn = m["snaps"][-1] if m["snaps"] else {}
    return {
        "days": days(s, t), "memories": robot.active_count(),
        "shifts": s.get("mood_shifts", 0) - m.get("shifts_at_start", 0),
        "forgot": store.count_memories("forgotten_at > ? AND kind NOT IN ('puzzle','dream','belief')", (since,)),
        "repairs": len(store.events_of("repair", since, 50)),
        "corrected": len(store.events_of("corrected", since, 50)),
        "dreams": store.count_memories("kind='dream' AND created_at > ?", (since,)),
        "noticed": len(m["noticed"]), "snaps": len(m["snaps"]),
        "top": habits.DOING[sn["doing"]][1] if sn.get("doing") else "",
        "feel_stage": feel["stage"] if feel else -1,
    }


def note(robot, t, text):
    m = st(robot.s)
    text = reading.speak(text, robot.s, robot.rng)[:320]
    m["notes"] = (m["notes"] + [{"at": t, "text": text}])[-config.MIRROR_NOTES_KEEP:]
    m["last_note"] = t


def nightly(robot, t):
    """Once a night: look at himself. At most one new thought about himself, a few nights apart."""
    s = robot.s
    m = st(s)
    started(s, t)
    if m.get("tally") and m["tally"]["day"] != _day(t):
        _commit(m, m["tally"])
    d = days(s, t)
    # the weekly look in the mirror (also the first night, so "then" is how he was when this started)
    if not m["snaps"] or t - m["snaps"][-1]["t"] >= config.MIRROR_SNAP_DAYS * 86400 - 3600:
        m["snaps"] = (m["snaps"] + [snapshot(robot, t)])[-80:]
    x = facts(robot, t, m)
    # keep what he noticed fresh, or let it go
    rows_days = max(1, len(_window(m, t)))
    shifts = len(robot.store.events_of("mood", t - rows_days * 86400, 400)) / float(rows_days)
    now = patterns(m, t, shifts)
    have = {k for k, _, _ in now}
    for n in list(m["noticed"]):
        if n["key"] in have:
            n["last"] = t
        elif t - n["last"] > config.MIRROR_FORGET_NIGHTS * 86400:
            m["noticed"].remove(n)
            robot.store.event(t, "self", "I don't think I'm like that any more: " + n["line"])
    if d < config.MIRROR_FIRST_DAY or t - m["last_new"] < config.MIRROR_GAP_DAYS * 86400 - 3600:
        _quiet_note(robot, t, m)
        return None
    new = _new_thought(robot, t, m, x, now)
    if new:
        m["last_new"] = t
        robot.store.event(t, "self", new)
    else:
        _quiet_note(robot, t, m)
    return new


def _new_thought(robot, t, m, x, now):
    """The one new thing tonight, in order: a question, a deeper answer, a pattern, a change."""
    order = ["wonder", "answer", "notice", "change"]
    robot.rng.shuffle(order)
    for kind in order:
        line = getattr(_Try, kind)(robot, t, m, x, now)
        if line:
            return line
    return None


class _Try:
    @staticmethod
    def wonder(robot, t, m, x, now):
        have = {w["key"] for w in m["wonders"]}
        for key, q, from_day, test, answers in WONDERS:
            if key in have or x["days"] < from_day or not test(x):
                continue
            m["wonders"].append({"key": key, "stage": 0, "since": t, "changed": t})
            note(robot, t, "I keep thinking about this: %s %s" % (q, _answer(key, 0, x)))
            return "I started wondering: " + q
        return None

    @staticmethod
    def answer(robot, t, m, x, now):
        for w in m["wonders"]:
            answers = WONDER_BY_KEY[w["key"]][4]
            if w["stage"] + 1 >= len(answers) or t - w["changed"] < config.MIRROR_ANSWER_DAYS * 86400 - 3600:
                continue
            if answers[w["stage"] + 1][1](x):
                w["stage"] += 1
                w["changed"] = t
                a = _answer(w["key"], w["stage"], x)
                note(robot, t, "%s I think I know a little more now. %s" % (WONDER_BY_KEY[w["key"]][1], a))
                return "I thought some more about \"%s\" %s" % (WONDER_BY_KEY[w["key"]][1], a)
        return None

    @staticmethod
    def notice(robot, t, m, x, now):
        if len(m["noticed"]) >= config.MIRROR_MAX_NOTICED:
            return None
        have = {n["key"] for n in m["noticed"]}
        groups = {n["group"] for n in m["noticed"]}
        for key, group, line in now:
            if key in have:
                continue
            if group in groups:      # replace the old line of this group (he changed)
                old = next(n for n in m["noticed"] if n["group"] == group)
                if old["key"] in {k for k, _, _ in now}:
                    continue
                m["noticed"].remove(old)
            m["noticed"].append({"key": key, "group": group, "line": line, "since": t, "last": t})
            note(robot, t, "something I noticed about me: " + line)
            return "I noticed something about how I feel: " + line
        return None

    @staticmethod
    def change(robot, t, m, x, now):
        snaps = m["snaps"]
        old = None
        for sn in snaps:
            if t - sn["t"] >= config.MIRROR_CHANGE_DAYS * 86400 - 3600:
                old = sn
        if not old:
            return None
        done = {c["key"]: c["at"] for c in m["changes"]}
        for key, line in compare(old, snaps[-1]):
            if t - done.get(key, 0) < config.MIRROR_CHANGE_DAYS * 86400:
                continue
            m["changes"] = (m["changes"] + [{"key": key, "text": line, "at": t}])[-20:]
            note(robot, t, line)
            return "I've changed: " + line
        return None


def _answer(key, stage, x):
    return WONDER_BY_KEY[key][4][stage][0].format(top=x.get("top") or "learn things")


def _quiet_note(robot, t, m):
    """On nights with nothing new, now and then he writes a little note anyway, about a thing he already knows
    about himself, if today showed it again."""
    if t - m["last_note"] < 2 * 86400 or robot.rng.random() > 0.35:
        return
    today = m["days"].get(_day(t)) or m["days"].get(_day(t - 3 * 3600)) or {}
    for n in m["noticed"]:
        if n["key"].startswith("slot|"):
            _, sl, mood = n["key"].split("|")
            if today.get("slots", {}).get(sl) == mood:
                note(robot, t, "%s again %s today. I knew I would be." % (MOODS_SAID[mood], SLOT_SAID[sl]))
                return
    if m["wonders"] and robot.rng.random() < 0.5:
        w = robot.rng.choice(m["wonders"])
        note(robot, t, "still thinking: %s" % WONDER_BY_KEY[w["key"]][1])


# ------------------------------------------------------------------ what he says and shows
def thought(robot):
    """A thought bubble about himself, when he's pondering or looking at the sky."""
    m = st(robot.s)
    pool = ["I wonder: " + WONDER_BY_KEY[w["key"]][1] for w in m["wonders"]]
    pool += [n["line"] for n in m["noticed"]]
    return robot.rng.choice(pool) if pool else None


def current_answer(s, key):
    m = st(s)
    w = next((w for w in m["wonders"] if w["key"] == key), None)
    if not w:
        return ""
    sn = m["snaps"][-1] if m["snaps"] else {}
    return _answer(key, w["stage"], {"top": habits.DOING[sn["doing"]][1] if sn.get("doing") else ""})


def chat_line(robot):
    """When a visitor asks about him: one thing he noticed, one thing he wonders, or how he changed."""
    m = st(robot.s)
    pool = []
    if m["noticed"]:
        pool.append("something I noticed about myself: " + robot.rng.choice(m["noticed"])["line"])
    if m["wonders"]:
        w = robot.rng.choice(m["wonders"])
        pool.append("I've been wondering %s %s" % (WONDER_BY_KEY[w["key"]][1], current_answer(robot.s, w["key"])))
    if m["changes"]:
        pool.append(m["changes"][-1]["text"])
    if not pool:
        return "I don't know much about myself yet. I've only just started looking."
    return robot.rng.choice(pool)


def public(s, t):
    m = st(s)
    return {
        "since": m["since"],
        "noticed": [{"line": n["line"], "since": n["since"]} for n in m["noticed"]],
        "wonders": [{"q": WONDER_BY_KEY[w["key"]][1], "a": current_answer(s, w["key"]), "since": w["since"],
                     "changed": w["changed"], "stage": w["stage"], "stages": len(WONDER_BY_KEY[w["key"]][4])}
                    for w in sorted(m["wonders"], key=lambda w: -w["changed"])],
        "notes": [{"at": n["at"], "text": n["text"]} for n in reversed(m["notes"])][:12],
        "changes": [{"at": c["at"], "text": c["text"]} for c in reversed(m["changes"])][:8],
        "then_now": then_and_now(s),
    }
