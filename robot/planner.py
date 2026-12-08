"""Why he does what he does, and (optionally) letting a language model choose.

Needs and moods are always plain maths in engine.py. When it is time to pick
the next action, the rules score every action. The *menu* is the actions that
score close to the best one (the things the rules would plausibly do anyway),
at most MENU_SIZE of them, and never anything the world forbids (charging in
the dark, pondering with an empty head).

With an AI key, shortly before a decision the model is shown his situation
(numbers and fixed words only, never visitor text) and the menu, and may pick
1 to 3 moves with a short reason. Each move is checked again against the menu
at the moment it would start; the world refuses moves that no longer fit.
No key, cap reached, a bad reply or a refused move: the rules decide, exactly
as before. The model can never change a need, a memory, fuel or progress.
"""
import json
import re

from . import config

PLACES = {
    "recharge": "the solar panel", "sleep": "his charging dock", "sort_racks": "the racks",
    "draw": "his easel", "research": "his terminal", "ponder": "the racks", "wander": "the dunes",
    "watch_sky": "his sky-watching spot", "tinker": "his tinker bench",
    "browse": "his own computer", "cafe": "the Tim Bolts kiosk",
    "garden": "his greenhouse", "visit": "Nimbus's weather station", "repair_shop": "Sprocket's Fix-It Booth",
    "shelter": "the back of the warehouse", "explore": "a far place", "workshop": "the Rusty Hammer workshop",
    "market": "the market stalls",
}
VERBS = {
    "recharge": "recharge", "sleep": "sleep", "sort_racks": "sort his racks", "draw": "draw",
    "research": "look things up", "ponder": "think things over", "wander": "wander",
    "watch_sky": "look for Earth", "tinker": "tinker",
    "browse": "read Wikipedia on his own computer", "cafe": "get a coffee at Tim Bolts",
    "garden": "look after his plants", "visit": "visit Nimbus", "repair_shop": "get a service at the Fix-It Booth",
    "shelter": "hide from the dust storm", "explore": "go exploring", "workshop": "build something at his workshop",
    "market": "go to the market",
}


def menu(scores):
    """The moves the rules offer right now, best first."""
    ok = {a: v for a, v in scores.items() if v > -1.0}
    if not ok:
        return []
    best = max(ok.values())
    near = sorted((a for a, v in ok.items() if v >= best - config.MENU_MARGIN), key=lambda a: -ok[a])
    return near[:config.MENU_SIZE]


def rule_why(robot, pick, now, info):
    """A short, true reason in plain words, from the numbers that made the rules pick it."""
    s = robot.s
    b, cu, co, lo = s["battery"], s["curiosity"], s["confusion"], s["loneliness"]
    if info.get("habit") == pick:
        return "it's what he usually does at this time of day"
    if info.get("whatson") == pick:
        from . import whatson
        key, ev = whatson.current(now)
        if key:
            return "it's on today: %s" % whatson.low(ev[0])
    if info.get("routine") == pick:
        return "it's how he starts most mornings"
    sky = info.get("weather")
    if sky == "frost" and pick == "wander":
        return "there's frost on the ground and he wants to build a frostbot"
    if sky == "sunset" and pick == "watch_sky":
        return "the sun is setting, and he loves a blue sunset"
    if sky in ("fog", "windy", "flurry") and pick in ("draw", "browse", "ponder", "research"):
        return {"fog": "it's foggy outside, so he stays in", "windy": "it's too windy to go out",
                "flurry": "ice crystals are falling, so he stays in"}[sky]
    if (info.get("learned") or (None,))[0] == pick:
        from . import brain
        return brain.why(pick, info["learned"][1])
    if info.get("fav") == pick:
        return "it's his favourite spot"
    if pick == "recharge":
        return "his battery is low and the sun is up" if b < 50 else "the sun is up, so he tops up his battery"
    if pick == "sleep":
        if b < 10:
            return "his battery is nearly empty"
        return "it's night on Mars" if info.get("night") else "he needs a rest"
    if pick == "sort_racks":
        if info.get("inbox"):
            return "there are new lessons to put on the racks"
        return "his head feels muddled and sorting helps" if co > 50 else "he likes his racks tidy"
    if pick == "research":
        if info.get("queue"):
            return "there are things waiting to be looked up"
        return "he is curious and wants to read"
    if pick == "browse" and any(p["status"] == "open" for p in s.get("promises") or []):
        return "he promised a visitor he'd look something up"
    if pick == "browse":
        return "he wants to entertain himself" if cu > 50 else "he feels like reading something fun"
    if pick == "cafe":
        if b < 40:
            return "he earned some coins and fancies a warm double-double for his battery"
        if lo > 55:
            return "he feels lonely, and the kiosk's speaker always says hello"
        return "he earned some coins with his research, so he treats himself"
    if pick == "garden":
        g = s.get("garden") or {}
        ps = [p for p in g.get("pots") or [] if p]
        if ps and min(p["water"] for p in ps) < config.GARDEN_THIRSTY:
            return "his plants are thirsty"
        if any(p is None for p in g.get("pots") or []) and sum((g.get("seeds") or {}).values()):
            return "he has seeds to plant"
        if any(p.get("bloomed_at") for p in ps):
            return "his plants are flowering and he wants to see them"
        return "he likes pottering in his greenhouse"
    if pick == "visit":
        n = s.get("neighbour") or {}
        if n.get("sore"):
            return "he wants to make up with %s after their argument" % n.get("name", "Nimbus")
        if lo > 55:
            return "he feels lonely and wants to see %s" % n.get("name", "Nimbus")
        return "he likes visiting his neighbour %s" % n.get("name", "Nimbus")
    if pick == "repair_shop":
        from . import body
        pw = s.get("parts_wear") or {}
        k = body.worst(pw)
        return "%s %s, and he has coins for a service" % (
            body.BODY_PARTS[k][0] if k else "something", "are worn" if k in ("treads", "plates") else "is worn")
    if pick == "shelter":
        return "a big dust storm is blowing, and storms scare him"
    if pick == "explore":
        return "he is curious about the far places and wants another look"
    if pick == "workshop":
        cur = (s.get("workshop") or {}).get("current")
        return "he is building something and wants to get on with it" if cur else "he has enough scrap to start building"
    if pick == "market":
        return "it's market day and the traders are here"
    if pick in ("research", "browse") and s.get("coins", 0) < config.COFFEE_PRICE and cu < 45:
        return "he is saving up coins for a coffee at Tim Bolts"
    if pick == "draw" and s.get("sketch_next"):
        return "he wants to draw %s, something he read about himself" % s["sketch_next"][0]["title"]
    if pick == "draw":
        return "he wants to draw something he remembers"
    if pick == "ponder":
        return "some things don't add up yet" if co > 40 else "he wants to remember things better"
    if pick == "wander":
        if s["parts"] == 0 and (s["wear"] > 45 or max((s.get("parts_wear") or {"x": 0}).values()) > 55):
            return "his body is worn and he hopes to find spare parts"
        return "he is curious about what's out there" if cu > 50 else "a walk in the dunes"
    if pick == "watch_sky":
        return "he feels lonely" if lo > 50 else "he likes to see where Earth is"
    if pick == "tinker":
        if s["parts"] > 0 and s["wear"] > config.REPAIR_FROM:
            return "he is worn and has a spare part to fit"
        return "he likes fiddling with his parts"
    return "it seemed like a good idea"


# ------------------------------------------------------------------ the optional model
def wants_plan(robot, now):
    """Is it time to ask the model? (cheap checks first; no calls while catching up)."""
    s, llm = robot.s, robot.llm
    if not llm or not llm.enabled or robot.catching_up:
        return False
    if s.get("plan") and now - s["plan"].get("at", 0) < config.PLAN_EXPIRES_MIN * 60:
        return False
    if s.get("left", 99) > config.PLAN_AHEAD_MIN or s.get("working"):
        return False
    return now - s.get("last_plan_ask", 0) >= config.LLM_ACT_EVERY_MIN * 60


def weather_words(now):
    from . import weather
    return weather.words(weather.now_view(now))


def prompt(robot, now, options):
    s = robot.s
    from .engine import hour
    data = {
        "battery": round(s["battery"]), "curiosity": round(s["curiosity"]),
        "confusion": round(s["confusion"]), "loneliness": round(s["loneliness"]),
        "mood": robot.mood(now), "hour_of_day": round(hour(now), 1),
        "dust_storm": bool(robot.storm_strength(now)), "body_wear": round(s["wear"]), "spare_parts": s["parts"],
        "weather": weather_words(now), "season": (s.get("season") or ""),
        "minutes_since_a_visitor": round((now - s["last_visit_at"]) / 60) if s.get("last_visit_at") else None,
        "doing_now": s["action"], "habits": [h["line"] for h in s.get("habits") or []][:6],
        "wants": [w["text"] for w in s.get("wants") or [] if w["status"] == "open"][:5],
        "menu": options,
    }
    return ("You choose what Bozo does next. Bozo is a fictional, broken old entertainment robot stranded "
            "on Mars, learning about Earth from visitors. Pick 1 to %d moves, in order, ONLY from 'menu' "
            "(you may repeat none). Give a short reason in his gentle style (max 15 words, no emojis). "
            "Reply with JSON only, exactly like {\"moves\": [\"wander\"], \"reason\": \"...\"}. "
            "His situation, as data: %s" % (config.PLAN_MAX_MOVES, json.dumps(data)))


def parse(text, options):
    """(moves, reason) from a model reply, or None if anything is off."""
    if not text:
        return None
    m = re.search(r"\{.*\}", str(text), re.S)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    moves, reason = data.get("moves"), data.get("reason")
    if not isinstance(moves, list) or not 1 <= len(moves) <= config.PLAN_MAX_MOVES or not isinstance(reason, str):
        return None
    if any(not isinstance(a, str) or a not in config.ACTIONS for a in moves) or moves[0] not in options:
        return None
    if len(set(moves)) != len(moves):
        return None
    from .safety import check_text
    reason, why = check_text(reason, 120)     # same filter as visitor text
    if not reason:
        return None
    return moves, reason


def make_plan(robot, now):
    """Ask the model for the next moves. Returns the plan or None (rules carry on)."""
    from .engine import day_key
    s = robot.s
    s["last_plan_ask"] = now
    options = menu(robot.base_scores(now)[0])
    if len(options) < 2:          # nothing to choose between: don't spend a call
        return None
    out = robot.llm.ask(prompt(robot, now, options), "act", day_key(now), max_tokens=90, temperature=0.7)
    got = parse(out, options)
    if not got:
        s["plans_failed"] = s.get("plans_failed", 0) + 1
        return None
    s["plan"] = {"moves": got[0], "reason": got[1], "at": now}
    s["plans_made"] = s.get("plans_made", 0) + 1
    return s["plan"]


def next_planned(robot, options, now):
    """The next planned move if the world still allows it; refused or stale moves are dropped."""
    s = robot.s
    plan = s.get("plan")
    if not plan:
        return None
    if now - plan.get("at", 0) > config.PLAN_EXPIRES_MIN * 60:
        s["plan"] = None
        return None
    while plan["moves"]:
        a = plan["moves"].pop(0)
        if a in options and not (a == s["action"] and s.get("streak", 0) >= 1):
            if not plan["moves"]:
                s["plan"] = None
            return a, plan["reason"]
        s["moves_refused"] = s.get("moves_refused", 0) + 1
    s["plan"] = None
    return None
