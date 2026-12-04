"""Weather and seasons at his spot on Mars (added 2026-12-04 at the owner's request).

Seasons are real: they follow Mars's solar longitude (Ls, see mars.py), so a
season lasts five to seven Earth months. His spot is in the south by default
(`BOZO_MARS_LATITUDE`), where autumn starts at Ls 0, winter at 90, spring at 180
and summer at 270.

It never rains on Mars, so his "bad weather" is what Mars really has, in
simple form: morning ice fog, thin water-ice clouds, frost on cold mornings
(it goes straight from ice to air by noon), a light flurry of ice crystals on
winter nights, windy days, and the dust storms in mars.py. Sunsets on Mars
are blue. How often each kind of day comes is tuned for the story, not
measured. The day's weather is worked out from the date and the season
alone (a hash, like whatson.py), so it is the same for everyone, can be
forecast, and nobody can change it.

What it does to him, all plain rules and small: a bit less sun for his panel
on grey or foggy days, colder nights cost a little battery, grey days are a
little lonelier, fog, wind and flurries keep him in, frost tempts him out to
build a frostbot, and a clear sunset pulls him to his sky-watching spot.
No fuel, no memories, no progress.
"""
import functools
import hashlib
import time

from . import config, mars

SEASONS_SOUTH = ["autumn", "winter", "spring", "summer"]     # Ls 0-90, 90-180, 180-270, 270-360
SEASONS_NORTH = ["spring", "summer", "autumn", "winter"]
SKY_WORDS = {"clear": "clear", "hazy": "a bit hazy", "clouds": "thin ice clouds", "windy": "windy"}
TEMPS = {   # (day high, night low) in about-degrees Celsius, before a little day-to-day wobble. Story numbers.
    "summer": (-5, -75), "spring": (-15, -85), "autumn": (-20, -85), "winter": (-40, -100)}

THOUGHTS = {
    "fog": ["ice fog this morning. the dunes are gone. hello? dunes?", "fog! I'll stay in until it lifts.",
            "everything is soft and white out there. I can't see my own antenna."],
    "frost": ["frost on everything! it crunches under my treads.", "the ground is sparkly. I want to build something.",
              "frost on my panel. I'll wait for the sun to wipe it off."],
    "clouds": ["thin ice clouds today. the sun looks like a coin through paper.", "a grey sort of day.",
               "clouds on Mars are made of ice. so are my toes, today."],
    "windy": ["the wind keeps pushing me sideways. I'll stay near the warehouse.", "windy! sand in every joint.",
              "I can hear the dunes moving."],
    "flurry": ["tiny ice crystals falling. they sparkle in my eye lamps.", "it's snowing! sort of. very small snow.",
               "ice flakes on my bow tie. I'm keeping very still."],
    "sunset": ["the sunset is blue again. Earth's are orange, they say. I'd like to see one.",
               "blue sunset. my favourite part of the day.", "the sky goes blue around the sun at sunset here. backwards!"],
    "cold": ["cold night. my battery feels it.", "so cold my bolts are tight. maybe that's good.",
             "brr. the coldest kind of quiet."],
}


def _h(*parts):
    return int(hashlib.sha256(("|".join((config.WEATHER_SEED,) + parts)).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def season_at(now):
    """{name, part (early/mid/late), ls, year}."""
    ls = mars.solar_longitude(now)
    names = SEASONS_SOUTH if config.MARS_LATITUDE < 0 else SEASONS_NORTH
    q = int(ls // 90) % 4
    within = (ls % 90) / 90.0
    return {"name": names[q], "part": "early" if within < 1 / 3 else "mid" if within < 2 / 3 else "late",
            "ls": round(ls, 1), "year": mars.mars_year(now), "within": within}


def _ramp(sea):
    """How wintry the season is, 0..1 (late autumn and early spring are part-way)."""
    name, w = sea["name"], sea["within"]
    if name == "winter":
        return 1.0
    if name == "autumn":
        return 0.1 + 0.8 * w
    if name == "spring":
        return 0.9 - 0.85 * w
    return 0.0


def _aphelion_clouds(ls):
    return 40 <= ls <= 140        # the season when thin water-ice clouds are common (the aphelion cloud belt)


@functools.lru_cache(maxsize=64)
def for_day(day):
    """The weather on a date ('YYYY-MM-DD'): pure, same answer for everyone."""
    now = time.mktime(time.strptime(day, "%Y-%m-%d")) + 12 * 3600
    sea = season_at(now)
    cold = _ramp(sea)
    r = _h(day, "sky")
    clouds = 0.32 if _aphelion_clouds(sea["ls"]) else 0.1
    windy = 0.22 if sea["name"] in ("spring", "summer") else 0.1
    if r < clouds:
        sky = "clouds"
    elif r < clouds + windy:
        sky = "windy"
    elif r < clouds + windy + 0.2:
        sky = "hazy"
    else:
        sky = "clear"
    frost = _h(day, "frost") < 0.05 + 0.6 * cold and sky != "windy"
    fog = not frost and _h(day, "fog") < 0.06 + 0.18 * cold
    flurry = _h(day, "flurry") < 0.22 * max(0.0, cold - 0.4) / 0.6 if cold > 0.4 else False
    hi, lo = TEMPS[sea["name"]]
    wob = int(round((_h(day, "temp") - 0.5) * 10))
    if sky == "clouds":
        hi -= 4
    return {"day": day, "season": sea["name"], "part": sea["part"], "sky": sky, "frost": frost, "fog": fog,
            "flurry": flurry, "high": hi + wob, "low": lo + wob - (6 if sky == "clear" else 0), "cold": round(cold, 2)}


def daylight(now):
    """(start, end) hours his panel works, a little longer in summer and shorter in winter."""
    return config.SEASON_DAYLIGHT.get(season_at(now)["name"], config.DAYLIGHT)


def today(now):
    from .engine import day_key
    return for_day(day_key(now))


def now_view(now, w=None):
    """What it's like outside right now (one dict, also used by the page)."""
    from .engine import hour, is_night
    w = w or today(now)
    h = hour(now)
    a, b = daylight(now)
    sunset = w["sky"] in ("clear", "hazy") and b - config.SUNSET_MIN / 60.0 <= h < b
    fog = w["fog"] and h < config.FOG_UNTIL and h >= 4
    frost = w["frost"] and h < config.FROST_UNTIL and h >= 2
    flurry = w["flurry"] and (h >= 23 or h < 5)
    phase = "night" if is_night(now) else "sunset" if sunset else "dawn" if h < a + 1 else "day"
    if flurry:
        key = "flurry"
    elif fog:
        key = "fog"
    elif frost:
        key = "frost"
    elif sunset:
        key = "sunset"
    else:
        key = w["sky"]
    temp = w["low"] if phase == "night" else w["high"] if 11 <= h < 17 else round((w["high"] + w["low"]) / 2)
    return {"key": key, "sky": w["sky"], "fog": fog, "frost": frost, "flurry": flurry, "sunset": sunset,
            "phase": phase, "temp": temp, "season": w["season"], "part": w["part"], "cold": w["cold"]}


def words(v):
    """'frost on the ground, clear, about -20 °C'."""
    bits = []
    if v["flurry"]:
        bits.append("a flurry of ice crystals")
    if v["fog"]:
        bits.append("morning ice fog")
    if v["frost"]:
        bits.append("frost on the ground")
    if v["sunset"]:
        bits.append("a blue sunset")
    if not bits or v["sky"] != "clear":
        bits.append(SKY_WORDS[v["sky"]])
    return "%s, about %d °C" % (", ".join(bits), v["temp"])


def solar(now, v=None):
    """Share of the usual sunlight reaching his panel because of the weather (storms are separate)."""
    v = v or now_view(now)
    f = config.SKY_SOLAR.get(v["sky"], 1.0)
    if v["fog"]:
        f *= config.FOG_SOLAR
    return f


def coldness(now, v=None):
    """0..1 how biting the night is (only at night)."""
    v = v or now_view(now)
    if v["phase"] != "night":
        return 0.0
    return max(0.0, min(1.0, (-v["temp"] - 60) / 45.0))


OUTDOOR = ("wander", "watch_sky", "visit", "garden")
INDOOR = ("draw", "browse", "ponder", "research")


def adjust(scores, now, s):
    """Weather nudges the rules' scores. Returns the reason word if it changed the picture, else ''."""
    v = now_view(now)
    why = ""
    if v["fog"] or v["flurry"] or v["sky"] == "windy":
        for a in OUTDOOR:
            if scores.get(a, -9) > -1 and not (a == "watch_sky" and v["sunset"]):
                scores[a] -= config.STAY_IN
        for a in INDOOR:
            if scores.get(a, -9) > -1:
                scores[a] += config.STAY_IN_INDOOR
        why = "flurry" if v["flurry"] else "fog" if v["fog"] else "windy"
    if v["frost"] and not frostbot_today(s, now) and scores.get("wander", -9) > -1:
        scores["wander"] += config.FROST_PLAY
        why = "frost"
    if v["sunset"] and scores.get("watch_sky", -9) > -1:
        scores["watch_sky"] += config.SUNSET_PULL
        why = "sunset"
    return why


def frostbot_today(s, now):
    from .engine import day_key
    return (s.get("frostbot") or {}).get("day") == day_key(now)


def step(robot, t, minutes):
    """Every step: the weather's small effects, its events, and the frostbot."""
    from .engine import day_key
    s = robot.s
    v = now_view(t)
    c = coldness(t, v)
    if c:
        s["battery"] -= config.COLD_NIGHT_DRAIN * c * minutes
    if v["sky"] == "clouds" and v["phase"] != "night":
        s["loneliness"] += config.GLOOM_LONELY * minutes
    seen = s.setdefault("weather_seen", {"day": "", "keys": []})
    if seen.get("day") != day_key(t):
        seen["day"], seen["keys"] = day_key(t), []
        w = today(t)
        sea = season_at(t)
        if s.get("season") != sea["name"]:
            if s.get("season"):
                s["seasons_seen"] = (s.get("seasons_seen") or [])[-11:] + [sea["name"]]
                robot.store.event(t, "season", "%s has come to my part of Mars. it will last for months." % sea["name"])
            s["season"] = sea["name"]
    key = v["key"]
    if key == "sunset" and s["action"] != "watch_sky":
        key = ""             # a sunset only goes in the log when he watches it
    if key in ("fog", "frost", "flurry", "sunset", "clouds", "windy") and key not in seen["keys"]:
        seen["keys"].append(key)
        text = {"fog": "ice fog this morning. I can't see the dunes.",
                "frost": "frost on the ground this morning. it crunches.",
                "flurry": "a light flurry of ice crystals is falling in the dark.",
                "sunset": "watched the sun set blue again.",
                "clouds": "thin ice clouds today. a grey sort of day.",
                "windy": "windy today. the dunes are on the move."}[key]
        robot.store.event(t, "weather", text)
        wc = s.setdefault("weather_counts", {})
        wc[key] = wc.get(key, 0) + 1
        if not robot.catching_up and s["action"] != "sleep" and robot.rng.random() < 0.6:
            s["thought"] = robot.rng.choice(THOUGHTS[key])[:160]
    fb = s.get("frostbot")
    if fb and not fb.get("gone") and (not v["frost"] or fb.get("day") != day_key(t)):
        fb["gone"] = True
        robot.store.event(t, "frostbot", "my frostbot is gone. frost here doesn't melt, it goes straight to air.")


def build_frostbot(robot, t):
    """At the end of a wander on a frosty morning: a little frost-and-dust figure by the door."""
    from .engine import day_key
    s = robot.s
    v = now_view(t)
    if not v["frost"] or frostbot_today(s, t):
        return None
    n = s.get("frostbots", 0) + 1
    s["frostbots"] = n
    s["frostbot"] = {"day": day_key(t), "at": t, "n": n, "gone": False}
    for k, d in config.FROSTBOT_FX.items():
        s[k] = max(0.0, min(100.0, s[k] + d))
    robot.store.event(t, "frostbot", robot.rng.choice([
        "built a little frostbot out of frost and dust by the door. it looks a bit like me.",
        "made a frostbot! two lumps, a rock for a nose, a bolt for a bow tie.",
        "built frostbot number %d. it will be gone by noon, so I said hello quickly." % n]))
    if not robot.catching_up:
        s["thought"] = "I made a frostbot! it's a bit lopsided. so am I."
    return s["frostbot"]


def forecast(day, sharp=0.8):
    """What a careful weather robot would say for that date: right most of the time, not always."""
    w = for_day(day)
    out = dict(w)
    if _h(day, "forecast") > sharp:          # her instruments are old
        out["sky"] = {"clear": "clouds", "hazy": "clear", "clouds": "clear", "windy": "hazy"}[w["sky"]]
        out["frost"] = not w["frost"] if w["cold"] > 0.2 else w["frost"]
        out["wrong"] = True
    return out


def forecast_words(f):
    bits = [SKY_WORDS[f["sky"]]]
    if f["frost"]:
        bits.insert(0, "frost in the morning")
    if f["fog"]:
        bits.insert(0, "fog in the morning")
    if f.get("flurry"):
        bits.append("ice flurries in the night")
    return ", ".join(bits)


def public(now, s=None):
    v = now_view(now)
    sea = season_at(now)
    from .engine import day_key
    tomorrow = for_day(day_key(now + 86400))
    fb = (s or {}).get("frostbot") or {}
    return {"now": v, "words": words(v), "season": sea["name"], "season_part": sea["part"], "ls": sea["ls"],
            "mars_year": sea["year"], "hemisphere": "south" if config.MARS_LATITUDE < 0 else "north",
            "daylight": list(daylight(now)),
            "season_text": "%s %s in the %s of Mars (Mars Year %d)" % (
                sea["part"], sea["name"], "south" if config.MARS_LATITUDE < 0 else "north", sea["year"]),
            "tomorrow": forecast_words(tomorrow),
            "frostbot": bool(fb and not fb.get("gone") and fb.get("day") == day_key(now))}
