"""Nimbus, his neighbour: an old weather-station robot over the ridge (added 2026-12-04 at the owner's request).

An original character. Nimbus is a tall, thin, very precise robot with a spinning
wind cup on her head who has measured the weather at the station over the ridge
for longer than she will say. She is kind underneath, but she likes being right.

Plain rules:

* They meet on about his second day, when she rolls over the ridge to check
  the wind. Before that she is not shown anywhere.
* Friendship (0..100, shown only as words) grows with every visit, either way,
  dips after an argument and grows again when they make up. It drifts down a
  little on days they don't see each other.
* She comes to his base now and then in the daytime (likelier as they get
  friendly and when she is in a good mood). He can roll over the ridge to her
  station (the `visit` action, scored by loneliness and friendship, once a day
  at most, never at night or in a thick storm).
* Visits ease his loneliness. Sometimes they argue (fixed, silly topics, or
  about tomorrow's weather, which the next day settles). If one of his parts
  is badly worn she tightens it for him. She always tells him the forecast.

Words only: she never teaches him facts, adds memories, changes fuel or
progress, and nothing she says comes from visitors.
"""
from . import config, weather

FRIEND_WORDS = [(0, "just getting to know each other"), (20, "neighbours"), (40, "friends"), (65, "good friends"), (85, "best friends")]
DOING = {"station": "reading her instruments at the weather station", "ridge": "walking the ridge with her wind cup",
         "visiting": "visiting Bozo", "host": "having Bozo over at her station", "resting": "resting in her shed"}
# silly things they disagree about: (topic, what he thinks, what she thinks)
ARGUMENTS = [
    ("which of the two moons is better", "Phobos, because it's fast", "Deimos, because it's calm"),
    ("whether dust devils are alive", "they dance, so they must be a bit alive", "they're warm air, nothing more"),
    ("what colour the sunset is", "blue", "\"periwinkle, technically\""),
    ("whether singing is useful", "it makes people happy", "it doesn't measure anything"),
    ("how many rivets he has", "two hundred and twelve", "two hundred and eleven, and one is a pebble"),
    ("whether rocks can be friends", "some of them, yes", "absolutely not"),
    ("whether a bow tie is a sensible thing to wear on Mars", "always", "never"),
    ("whose antenna is taller", "his, when he stretches", "hers, by a whole hand"),
]
MAKE_UP = ["{n} and I made up. she said I was \"not entirely wrong\". that's a lot, for {n}.",
           "made up with {n}. we agreed to disagree, which she says is \"statistically sound\".",
           "{n} brought a spare bolt as a sorry. I gave her a drawing. we're fine."]
VISIT_LINES = ["{n} rolled over the ridge to say hello. she says tomorrow will be {f}.",
               "{n} came by with her wind cup spinning. forecast for tomorrow: {f}.",
               "my neighbour {n} visited. she checked my thermometer and said I'm doing it wrong. tomorrow: {f}."]
HOST_LINES = ["rolled over the ridge to see {n} at her weather station. she showed me her barometer.",
              "visited {n}. we sat on her steps and watched the wind cups spin.",
              "went over the ridge to {n}'s station. she let me read a thermometer. it said cold."]
THOUGHTS = ["{n} says I talk too much. she says it very politely.", "I wonder what {n} is measuring right now.",
            "{n} knows every kind of cloud. I know three.", "going to see {n}. I hope she's in a good mood."]


def fresh(t):
    return {"name": config.NEIGHBOUR_NAME, "met": False, "friend": 10.0, "grumpy": 0.5, "doing": "station",
            "at_bozo_until": 0, "visits_in": 0, "visits_out": 0, "arguments": 0, "made_up": 0, "helped": 0,
            "sore": None, "bet": None, "last_seen": 0, "day": "", "came_today": False, "went_today": 0}


def words(f):
    w = FRIEND_WORDS[0][1]
    for at, n in FRIEND_WORDS:
        if f >= at:
            w = n
    return w


def _n(s):
    return (s.get("neighbour") or {}).get("name", config.NEIGHBOUR_NAME)


def is_over(s, t):
    n = s.get("neighbour")
    return bool(n and n["met"] and t < n.get("at_bozo_until", 0))


def can_visit(s, t, night, storm):
    n = s.get("neighbour")
    return bool(n and n["met"] and not night and storm < 0.5 and not is_over(s, t)
                and n.get("went_today", 0) < config.VISIT_PER_DAY and s["battery"] >= 20)


def score(s, t, night, storm):
    if not can_visit(s, t, night, storm):
        return -9
    n = s["neighbour"]
    v = 0.0 + s["loneliness"] / 100 * config.VISIT_PULL_LONELY + n["friend"] / 100 * config.VISIT_PULL_FRIEND
    if n.get("sore"):
        v += 0.1       # he wants to make up
    if t - n.get("last_seen", 0) > 3 * 86400:
        v += 0.1       # he misses her
    return v + 0.05


def _new_day(robot, t):
    from .engine import day_key
    n = robot.s["neighbour"]
    d = day_key(t)
    if n.get("day") == d:
        return False
    if n.get("day") and t - n.get("last_seen", 0) > 86400:
        n["friend"] = max(0.0, n["friend"] + config.NEIGHBOUR_FRIEND_DRIFT)
    n["day"], n["came_today"], n["went_today"] = d, False, 0
    n["grumpy"] = round(robot.rng.uniform(0.2, 0.9), 2)      # how she got out of bed today
    _settle_bet(robot, t)
    # will she come over today, and when?
    chance = config.NEIGHBOUR_VISIT_CHANCE * (0.6 + n["friend"] / 100) * (1.2 - n["grumpy"] * 0.5)
    n["plan"] = robot.rng.uniform(9.5, 17.5) if n["met"] and robot.rng.random() < chance else None
    return True


def _settle_bet(robot, t):
    """Yesterday's argument about today's weather: the weather settles it."""
    from .engine import day_key
    n = robot.s["neighbour"]
    bet = n.get("bet")
    if not bet or bet["day"] != day_key(t):
        return
    n["bet"] = None
    real = weather.for_day(bet["day"])["sky"]
    name = n["name"]
    if real == bet["hers"] and real != bet["his"]:
        text = "%s was right about the weather again: %s. she didn't even say \"told you\". she just smiled." % (
            name, weather.SKY_WORDS[real])
    elif real == bet["his"] and real != bet["hers"]:
        text = "I was right about the weather! %s, like I said. %s says her instruments need oiling." % (
            weather.SKY_WORDS[real], name)
        n["grumpy"] = min(1.0, n["grumpy"] + 0.1)
    else:
        text = "%s and I were both wrong about the weather. it's %s. we're calling it a draw." % (
            name, weather.SKY_WORDS[real])
    robot.store.event(t, "neighbour", text)


def step(robot, t, minutes, night, daylight, storm):
    """Every step: first meeting, her visits to him, and their end."""
    from .engine import hour
    s = robot.s
    n = s.get("neighbour")
    if not n:
        return
    _new_day(robot, t)
    h = hour(t)
    if not n["met"]:
        if t - s.get("born_at", t) >= (config.NEIGHBOUR_MEET_DAY - 1) * 86400 and daylight and 13 <= h < 17 and storm < 0.5:
            n["met"], n["last_seen"], n["at_bozo_until"] = True, t, t + 40 * 60
            n["doing"], n["came_today"] = "visiting", True
            robot.store.event(t, "neighbour", "a tall robot with a spinning wind cup on her head rolled over the ridge. "
                                               "her name is %s. she runs the old weather station over there. "
                                               "I have a neighbour!" % n["name"])
            s["loneliness"] = max(0.0, s["loneliness"] - 15)
            if not robot.catching_up:
                s["thought"] = "a neighbour! her name is %s. she says my antenna is crooked." % n["name"]
        return
    if is_over(s, t):
        if s["action"] != "sleep":
            s["loneliness"] = max(0.0, s["loneliness"] + config.NEIGHBOUR_COMFORT * minutes)
        if t + minutes * 60 >= n["at_bozo_until"]:
            n["doing"] = "station"
        return
    if s["action"] == "visit":
        n["doing"] = "host"
        return
    plan = n.get("plan")
    if plan and not n["came_today"] and h >= plan and daylight and storm < 0.5 and s["action"] not in ("sleep", "visit"):
        n["came_today"] = True
        n["plan"] = None
        n["at_bozo_until"] = t + robot.rng.randint(*config.NEIGHBOUR_VISIT_MIN) * 60
        n["doing"] = "visiting"
        n["visits_in"] += 1
        _together(robot, t, host=False)
        return
    n["doing"] = "resting" if night else "ridge" if 11 <= h < 13 else "station"


def _together(robot, t, host):
    """A visit, either way: friendship, maybe an argument or making up, maybe a repair, the forecast."""
    from .engine import day_key
    from . import body
    s = robot.s
    n = s["neighbour"]
    name = n["name"]
    n["last_seen"] = t
    n["friend"] = min(100.0, n["friend"] + config.NEIGHBOUR_FRIEND_VISIT * (1 - n["friend"] / 110.0))   # slower near the top
    fc = weather.forecast(day_key(t + 86400))
    if host:
        robot.store.event(t, "neighbour", robot.rng.choice(HOST_LINES).format(n=name))
    else:
        robot.store.event(t, "neighbour", robot.rng.choice(VISIT_LINES).format(n=name, f=weather.forecast_words(fc)))
    argued = ""
    if n.get("sore"):
        n["sore"] = None
        n["made_up"] += 1
        n["friend"] = min(100.0, n["friend"] + config.NEIGHBOUR_FRIEND_MAKEUP)
        robot.store.event(t, "neighbour", robot.rng.choice(MAKE_UP).format(n=name))
        argued = "(they made up after last time)"
    elif robot.rng.random() < config.NEIGHBOUR_ARGUE * (0.5 + n["grumpy"]):
        argued = _argue(robot, t, fc)
    pw = s.get("parts_wear") or {}
    k = body.worst(pw)
    if k and pw[k] >= config.NEIGHBOUR_HELP_FROM and robot.rng.random() < 0.3:
        body.fix(pw, k, config.NEIGHBOUR_HELP_FIX)
        n["helped"] += 1
        robot.store.event(t, "repair", "%s tightened %s for me with her little screwdriver." % (
            name, body.BODY_PARTS[k][0].replace("his ", "my ")))
    if not robot.catching_up and s["action"] != "sleep":
        s["thought"] = robot.rng.choice([
            "%s is here! she says tomorrow will be %s." % (name, weather.forecast_words(fc)),
            "hello, %s! she's measuring my shadow. I don't know why." % name,
            "%s says hello. well, she says \"good afternoon, Bozo\". same thing." % name])[:160]
    from . import nimbus_talk
    nimbus_talk.record(robot, t, host, argued)      # a little transcript for the page


def _argue(robot, t, fc):
    from .engine import day_key
    s = robot.s
    n = s["neighbour"]
    name = n["name"]
    n["arguments"] += 1
    n["friend"] = max(0.0, n["friend"] + config.NEIGHBOUR_FRIEND_ARGUE)
    n["sore"] = {"at": t}
    for k, v in config.NEIGHBOUR_ARGUE_FX.items():
        s[k] = max(0.0, min(100.0, s[k] + v))
    if robot.rng.random() < 0.35:       # a bet on tomorrow's weather
        his = robot.rng.choice([k for k in weather.SKY_WORDS if k != fc["sky"]])
        n["bet"] = {"day": day_key(t + 86400), "his": his, "hers": fc["sky"]}
        text = "%s and I argued about tomorrow's weather. she says %s. I say %s. we'll see!" % (
            name, weather.SKY_WORDS[fc["sky"]], weather.SKY_WORDS[his])
    else:
        topic, mine, hers = robot.rng.choice(ARGUMENTS)
        text = "%s and I argued about %s. I said %s. she said %s. I rolled home a bit cross." % (name, topic, mine, hers)
    robot.store.event(t, "neighbour", text)
    return "(they argued: " + text.split(" argued about ", 1)[1].split(". we'll see!")[0].split(". I rolled")[0] + ")"


def visit_start(robot, t):
    n = robot.s.get("neighbour")
    if n:
        n["went_today"] = n.get("went_today", 0) + 1
        n["visits_out"] += 1
        n["doing"] = "host"
        _together(robot, t, host=True)


def thought(robot):
    return robot.rng.choice(THOUGHTS).format(n=_n(robot.s))


def public(s, t):
    n = s.get("neighbour")
    if not n or not n["met"]:
        return None
    over = is_over(s, t)
    return {"name": n["name"], "friendship": words(n["friend"]), "doing": "visiting Bozo" if over else
            DOING.get(n.get("doing"), n.get("doing")), "over": over, "host": s["action"] == "visit",
            "visits": n["visits_in"] + n["visits_out"], "arguments": n["arguments"], "made_up": n["made_up"],
            "helped": n["helped"], "sore": bool(n.get("sore")), "mood": "grumpy" if n["grumpy"] > 0.7 else
            "cheerful" if n["grumpy"] < 0.35 else "busy"}
