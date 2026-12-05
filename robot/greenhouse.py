"""The greenhouse as a working life-support facility (added 2026-12-05 at the owner's request).

His garden (robot/garden.py) now lives in a real little Mars greenhouse, big enough for him and a
visitor to walk in. It only works because a row of machines keeps it alive, the way a real
greenhouse on Mars would need them:

* power: a solar array and a battery bank (dust on the panels and dust storms cut the power;
  when the battery runs low the machines shut down in order: lights, oxygen maker, heater last;
  in a big dust storm it hunkers down: no grow lights, a cooler thermostat),
  and a backup fuel cell that turns the oxygen maker's stored hydrogen (with a little oxygen) back
  into power when the battery is nearly flat;
* an oxygen maker that splits water into oxygen and hydrogen and keeps the air at about 21 %;
* an air handler: fans, a dust filter and a pump that pulls in thin Mars air for its carbon
  dioxide (the plants' food) and to top up the pressure;
* water recovery: an ice melter fed from a hopper, and a condenser that catches the water the
  plants breathe out, through a filter into the water tank;
* drip irrigation with a nutrient doser, so the pots are watered and fed;
* a heater (Mars nights are about -70 C), grow lights for nights and dust storms, and the
  pressure hull with its airlock.

Every number is a plain rule, one engine minute at a time. Machines wear while they run and
now and then develop a fault (a clogged filter, a frozen line, a burnt-out heating element...).
A fault stops that machine, and the readings drift: the air goes stale, the tank empties, the
greenhouse gets cold at night, the pots dry out. His greenhouse shift (the `garden` action) is
the job of looking after all that: he fixes faults first, then hand-waters if the drip line is
down, brushes dust off the panels, hauls ice to the melter, mixes nutrients, reads the gauges
into his logbook, and then tends his plants. Faults and chores pull him there (a real emergency
even at night); everything works with no visitors at all.

Words and readings only: no fuel, no memories, no progress, and his own needs are only touched
through the `garden` action as before.
"""
from . import config

# key: (name, what it does, place in the 3D greenhouse)
MACHINES = {
    "solar": ("solar array, battery bank and fuel cell", "makes and stores the power for everything"),
    "oxygen": ("oxygen maker", "splits water into oxygen and hydrogen"),
    "air": ("air handler", "fans, a dust filter and a pump that pulls in Mars air for carbon dioxide and pressure"),
    "water": ("water recovery", "melts ice and catches the water the plants breathe out, then filters it"),
    "irrigation": ("drip irrigation and nutrient doser", "waters and feeds every pot through little drip lines"),
    "heater": ("heater", "keeps the greenhouse warm through the -70 C nights"),
    "lights": ("grow lights", "light the plants at night and in dust storms"),
    "hull": ("pressure hull and airlock", "keeps the air in"),
}
ORDER = list(MACHINES)

# machine: [(what went wrong, what he did to fix it)]
FAULTS = {
    "solar": [("a cable came loose in the solar junction box", "tightened the loose cable in the solar junction box")],
    "oxygen": [("the oxygen maker's cell stack is worn and only fizzes", "swapped a worn cell in the oxygen maker's stack"),
               ("the water feed to the oxygen maker is blocked", "cleared the blocked water feed to the oxygen maker")],
    "air": [("the air handler's dust filter is clogged", "changed the clogged dust filter in the air handler"),
            ("a fan bearing in the air handler is squealing", "greased the squealing fan bearing")],
    "water": [("the water recovery filter is clogged", "rinsed and refitted the water recovery filter"),
              ("the ice feed line froze solid", "thawed the frozen ice feed line with a heat gun")],
    "irrigation": [("a drip line is blocked", "cleared the blocked drip line, one nozzle at a time"),
                   ("the irrigation pump lost its prime", "re-primed the irrigation pump")],
    "heater": [("the heater's element burnt out", "fitted a new heating element")],
    "lights": [("a grow light panel went dark", "replaced the dead grow light panel")],
    "hull": [("a door seal on the airlock is leaking", "patched the leaking airlock door seal")],
}
TASK_WORDS = {
    "fix": "fixing the %s", "water": "watering the pots by hand", "brush": "brushing dust off the solar panels",
    "ice": "hauling ice to the melter", "mix": "mixing a new batch of nutrients", "rounds": "reading the gauges",
    "tend": "tending the plants",
}
# where each task happens (the page walks him there)
TASK_PLACE = {"water": "beds", "brush": "solar", "ice": "water", "mix": "irrigation", "rounds": "panel", "tend": "beds"}
THOUGHTS = {
    "fix": ["{m}... let's see what's wrong with you.", "a little wrench, a little patience.", "hold still, {m}. this won't hurt."],
    "water": ["the drip line is down, so it's the can today.", "a sip for you, and a sip for you."],
    "brush": ["dust off, sun on.", "swish, swish. clean panels, more power."],
    "ice": ["ice from the drill, into the melter. heavy!", "one more block of old Mars ice."],
    "mix": ["a spoon of this, a splash of that. plant soup.", "mixing the plant food. careful with the measures."],
    "rounds": ["oxygen {o2}%. warm enough. pressure fine. I write it all down.", "reading the gauges, one by one."],
    "tend": ["the greenhouse hums. everything is working.", "the fans whirr, the drips drip. I like this sound."],
}


def C(name, default):
    return getattr(config, name, default)


def fresh(t):
    return {"machines": {k: {"wear": 5.0 + i * 2.0, "fault": None, "on": True} for i, k in enumerate(ORDER)},
            "battery": 80.0, "h2": 60.0, "dust": 10.0, "water": 180.0, "ice": 60.0, "nutrients": 80.0, "o2_store": 70.0,
            "temp": 19.0, "o2": 21.0, "co2": 900.0, "humidity": 60.0, "pressure": C("GH_PRESSURE", 70.0),
            "heat_on": False, "lights_on": False, "since": t, "rounds_at": t, "log": [], "job": None, "queue": [],
            "fixed": 0, "faults": 0, "power_cuts": 0, "alarms": [], "out_temp": -40.0}


def ensure(g, t):
    if g is not None and not g.get("plant"):
        g["plant"] = fresh(t)
    return g.get("plant") if g else None


def outside_temp(daylight, season, storm):
    base = -18.0 if daylight else -70.0
    base += {"summer": 8, "spring": 0, "autumn": -5, "winter": -18}.get(season, 0)
    if storm:          # dust storms keep nights warmer and days colder
        base += (10 if not daylight else -8) * storm
    return base


def works(f, k):
    m = f["machines"][k]
    return m["fault"] is None and m["on"]


def faults(f):
    return [k for k in ORDER if f["machines"][k]["fault"]]


def alarms(f, g):
    """The warnings on his panel (plain words), most urgent first."""
    out = []
    from . import garden as _g
    if f["temp"] < C("GH_COLD", 8.0):
        out.append("cold")
    if f["pressure"] < C("GH_PRESSURE_LOW", 55.0):
        out.append("pressure low")
    if f["o2"] < 19.0:
        out.append("oxygen low")
    if f["battery"] < 15:
        out.append("battery low")
    if f["water"] < 25:
        out.append("water low")
    if any(p["water"] < config.GARDEN_WILT for p in _g.plants(g)):
        out.append("plants wilting")
    if f["co2"] < 450:
        out.append("CO2 low")
    if f["nutrients"] < 10:
        out.append("no nutrients")
    return out


def critical(f, g, night=False):
    """Something that can't wait: the cold, the pressure (and, by day, wilting plants)."""
    a = set(alarms(f, g))
    return bool({"cold", "pressure low"} & a) or (not night and "plants wilting" in a)


# ------------------------------------------------------------------ one minute of the machines
def step(robot, t, minutes, daylight, storm, season):
    s = robot.s
    g = s.get("garden")
    if not g:
        return
    f = ensure(g, t)
    from . import garden as _g
    plants = _g.plants(g)
    n = len(plants)
    M = f["machines"]
    out = outside_temp(daylight, season, storm)
    f["out_temp"] = out

    # power: sun in, machines out; low battery sheds the lights, then the oxygen maker, the heater last
    sun = (1.0 if daylight else 0.0) * (1 - 0.85 * storm) * (1 - f["dust"] / 100 * 0.8)
    made = C("GH_SOLAR", 2.0) * sun * (1 if works(f, "solar") else 0)
    shed = f["battery"] < 3
    M["lights"]["on"] = not (f["battery"] < 40)      # the lights go first, early, to save the heater's power
    M["oxygen"]["on"] = not (f["battery"] < 12)
    M["heater"]["on"] = not shed
    for k in ("air", "water", "irrigation"):
        M[k]["on"] = not shed
    # in a big dust storm the greenhouse hunkers down, like rovers do: no grow lights, a cooler thermostat
    hunker = storm > 0.6
    f["hunker"] = hunker
    # grow lights: at night and in thick dust, to stretch the plants' day
    f["lights_on"] = works(f, "lights") and n > 0 and (not daylight or storm > 0.4) and not hunker
    # heater: a thermostat between 18 and 22 C (10 and 14 C when hunkering down)
    lo, hi = (10, 14) if hunker else (18, 22)
    if f["temp"] < lo:
        f["heat_on"] = True
    elif f["temp"] > hi:
        f["heat_on"] = False
    heating = f["heat_on"] and works(f, "heater")
    making_o2 = works(f, "oxygen") and f["o2_store"] < (50 if hunker else 100) and f["water"] > 5
    load = C("GH_BASE_LOAD", 0.15) + (0.6 if heating else 0) + (0.35 if f["lights_on"] else 0) + (0.25 if making_o2 else 0)
    # the backup fuel cell: hydrogen from the oxygen maker (and a little stored oxygen) back into power
    f["fuel_cell"] = False
    if f["battery"] < 6 and load > made and f.get("h2", 0) > 0 and f["o2_store"] > 1 and works(f, "solar"):
        fc = min(C("GH_FUEL_CELL", 0.9), load - made)
        f["h2"] = max(0.0, f.get("h2", 0) - fc * 0.05 * minutes)
        f["o2_store"] = max(0.0, f["o2_store"] - fc * 0.02 * minutes)
        made += fc
        f["fuel_cell"] = True
    f["battery"] = max(0.0, min(100.0, f["battery"] + (made - load) * minutes / C("GH_BATTERY", 16.0)))
    if f["battery"] <= 0 and not f.get("cut"):
        f["cut"] = True
        f["power_cuts"] += 1
        robot.store.event(t, "garden", "the greenhouse battery ran flat. the machines went quiet one by one.")
    elif f["battery"] > 10:
        f["cut"] = False
    # dust settles on the panels, more in a storm
    f["dust"] = min(100.0, f["dust"] + (C("GH_DUST", 0.004) + 0.012 * storm) * minutes)

    # heat: sunlight through the glass, the heater, and the cold outside leaking in
    gain = 0.07 * sun + (0.3 if heating else 0)
    f["temp"] += (gain - (f["temp"] - out) * 0.002) * minutes

    # water: the oxygen maker uses some, the pots drink, the condenser and the ice melter give back
    air_ok = works(f, "air")
    water_ok = works(f, "water")
    irrigating = works(f, "irrigation") and f["water"] > 2
    use = (0.004 if making_o2 else 0)
    if irrigating:
        for p in plants:
            if p["water"] < 85:
                add = min(85 - p["water"], 0.12 * minutes)
                p["water"] += add
                use += add * 0.05 / minutes
        f["nutrients"] = max(0.0, f["nutrients"] - 0.0008 * n * minutes)
    transpire = 0.0025 * n * (1 if f["temp"] > 5 else 0.2)
    f["humidity"] = max(20.0, min(98.0, f["humidity"] + (transpire * 8 - (0.03 if air_ok else 0.004) * (f["humidity"] - 45) / 15) * minutes))
    back = transpire * 0.85 if air_ok and water_ok else 0.0
    melt = 0.0
    if water_ok and f["ice"] > 0 and f["water"] < C("GH_TANK", 250.0):
        melt = min(f["ice"], 0.012 * minutes)
        f["ice"] -= melt
    f["water"] = max(0.0, min(C("GH_TANK", 250.0), f["water"] + (back - use) * minutes + melt))

    # air: the oxygen maker fills the tanks, a regulator lets it into the room; plants make a little
    if making_o2:
        f["o2_store"] = min(100.0, f["o2_store"] + 0.06 * minutes)
        f["h2"] = min(100.0, f.get("h2", 0) + 0.06 * minutes)
    photo = n * (1 if (daylight or f["lights_on"]) and f["temp"] > 5 else 0)
    f["o2"] += (photo * 0.0004 - 0.0015 - (0.002 if M["hull"]["fault"] else 0)) * minutes
    if f["o2"] < 20.8 and f["o2_store"] > 0:
        top = min(21.0 - f["o2"], 0.02 * minutes, f["o2_store"] / 5)
        f["o2"] += top
        f["o2_store"] -= top * 5
    f["o2"] = max(10.0, min(23.0, f["o2"]))
    # carbon dioxide: plants eat it in the light, the air handler pulls in more (Mars air is mostly CO2)
    f["co2"] += (-photo * 0.6 + (n * 0.25 if not photo else 0) + (12 if air_ok and f["co2"] < 1000 else 0) - 2.0) * minutes
    f["co2"] = max(250.0, min(2000.0, f["co2"]))
    # pressure: a leaking seal lets it out; the air handler tops it up from Mars air
    leak = 0.0005 + (0.03 if M["hull"]["fault"] else 0)
    topup = 0.02 if air_ok and f["pressure"] < C("GH_PRESSURE", 70.0) else 0
    f["pressure"] = max(10.0, min(C("GH_PRESSURE", 70.0) + 1, f["pressure"] + (topup - leak) * minutes))

    # what the room does to the plants: light, warmth, food and air (garden.step reads this)
    light = 1.0 if daylight and storm < 0.4 else (C("GH_LAMP_LIGHT", 0.45) if f["lights_on"] else (1 - 0.6 * storm if daylight else 0.25))
    warm = 1.0 if 15 <= f["temp"] <= 30 else 0.5 if 5 <= f["temp"] <= 35 else 0.0
    fed = 1.0 if f["nutrients"] > 5 else 0.6
    co2k = 1.0 if f["co2"] >= 600 else 0.75
    pres = 1.0 if f["pressure"] >= 50 else 0.4
    g["env"] = {"light": light, "k": warm * fed * co2k * pres}
    hurt = (0.04 if f["temp"] < 2 else 0) + (0.02 if f["pressure"] < 35 else 0)
    if hurt:
        for p in plants:
            p["health"] -= hurt * minutes
        if not f.get("hurt_said"):
            f["hurt_said"] = True
            robot.store.event(t, "garden", "it's too %s in the greenhouse. the plants are suffering." %
                              ("cold" if f["temp"] < 2 else "thin"))
    elif f["temp"] > 10 and f["pressure"] > 45:
        f["hurt_said"] = False

    # wear and faults: a working machine wears a little; a worn one breaks more often
    for k in ORDER:
        m = M[k]
        running = m["on"] and m["fault"] is None and (k != "heater" or heating) and (k != "lights" or f["lights_on"])
        if not running:
            continue
        m["wear"] = min(100.0, m["wear"] + C("GH_WEAR", 0.0035) * minutes * (1 + (storm if k in ("solar", "air") else 0)))
        chance = C("GH_FAULT", 0.00004) * (0.3 + m["wear"] / 100 * 1.7) * minutes
        if k == "water" and out < -60:
            chance *= 1.5          # lines freeze on the coldest nights
        if robot.rng.random() < chance:
            what = robot.rng.choice(FAULTS[k])
            m["fault"] = what[0]
            m["fix"] = what[1]
            m["since"] = t
            f["faults"] += 1
            robot.store.event(t, "garden", "uh oh. " + what[0] + ".")

    f["alarms"] = alarms(f, g)

    # his shift: work through the jobs one at a time
    if s["action"] == "garden":
        _work(robot, f, g, t, minutes)


# ------------------------------------------------------------------ his shift
def plan(f, g, t):
    """The jobs for a shift, most urgent first: [(task, machine or "")]."""
    from . import garden as _g
    jobs = [("fix", k) for k in sorted(faults(f), key=lambda k: ORDER.index(k) if k not in ("heater", "hull") else -1)]
    if not works(f, "irrigation") and any(p["water"] < config.GARDEN_THIRSTY for p in _g.plants(g)):
        jobs.append(("water", ""))
    if f["dust"] > 35:
        jobs.append(("brush", ""))
    if f["ice"] < 20:
        jobs.append(("ice", ""))
    if f["nutrients"] < 30:
        jobs.append(("mix", ""))
    if t - f.get("rounds_at", 0) > 8 * 3600:
        jobs.append(("rounds", ""))
    return jobs


TASK_MIN = {"fix": 12, "water": 6, "brush": 10, "ice": 12, "mix": 8, "rounds": 5}


def start(robot, t):
    """Start of a greenhouse shift: plan the jobs."""
    g = robot.s.get("garden")
    if not g:
        return
    f = ensure(g, t)
    f["queue"] = [list(j) for j in plan(f, g, t)]
    f["job"] = None
    _next(f)


def _next(f):
    if f["queue"]:
        task, mk = f["queue"].pop(0)
        f["job"] = {"task": task, "machine": mk, "left": TASK_MIN.get(task, 6)}
    else:
        f["job"] = {"task": "tend", "machine": "", "left": 0}


def _work(robot, f, g, t, minutes):
    j = f.get("job")
    if not j:
        _next(f)
        j = f["job"]
    if j["task"] == "tend":
        return
    if j["task"] == "water":
        from . import garden as _g
        for p in _g.plants(g):
            p["water"] = min(100.0, p["water"] + config.GARDEN_WATERING * minutes)
    j["left"] -= minutes
    if j["left"] > 0:
        return
    task, mk = j["task"], j["machine"]
    if task == "fix" and f["machines"][mk]["fault"]:
        m = f["machines"][mk]
        robot.store.event(t, "garden", m.get("fix") or ("fixed the " + MACHINES[mk][0]))
        m["fault"] = None
        m["wear"] = max(0.0, m["wear"] - C("GH_FIX_WEAR", 45))
        f["fixed"] += 1
    elif task == "brush":
        f["dust"] = 3.0
    elif task == "ice":
        f["ice"] = min(C("GH_HOPPER", 80.0), f["ice"] + 60.0)
        robot.store.event(t, "garden", "hauled ice from the drill outside and filled the melter's hopper.")
    elif task == "mix":
        f["nutrients"] = 100.0
    elif task == "rounds":
        f["rounds_at"] = t
        _log(f, t)
        # and a little looking-after for the most worn machine that still works
        ok = [k for k in ORDER if not f["machines"][k]["fault"]]
        if ok:
            k = max(ok, key=lambda k: f["machines"][k]["wear"])
            f["machines"][k]["wear"] = max(0.0, f["machines"][k]["wear"] - C("GH_SERVICE", 30))
            f["serviced"] = k
    _next(f)


def _log(f, t):
    line = {"at": t, "temp": round(f["temp"], 1), "o2": round(f["o2"], 1), "co2": int(f["co2"]),
            "pressure": round(f["pressure"], 1), "water": int(f["water"]), "battery": int(f["battery"]),
            "note": ", ".join(f["alarms"]) or "all normal"}
    f["log"] = (f.get("log") or [])[-11:] + [line]


def finish(robot, t):
    g = robot.s.get("garden")
    f = (g or {}).get("plant")
    if f:
        f["job"] = None
        f["queue"] = []


def pull(s, t, daylight):
    """Extra pull toward a greenhouse shift from faults and chores (added to garden.score)."""
    g = s.get("garden")
    f = (g or {}).get("plant")
    if not f:
        return 0.0
    v = min(0.5, 0.3 * len(faults(f)))
    if critical(f, g):
        v += 0.35
    chores = sum(1 for task, _ in plan(f, g, t) if task in ("brush", "ice", "mix"))
    v += min(0.2, 0.08 * chores)
    if f["dust"] > 60 or (f["battery"] < 25 and f["dust"] > 35) or f["nutrients"] < 12 or f["ice"] < 8:
        v += 0.3             # dusty panels and a flat battery, no plant food, no ice: it can't wait
    if t - f.get("rounds_at", 0) > 20 * 3600:
        v += 0.12
    return v


def night_call(s, t):
    """At night he only goes out for a real emergency (cold, pressure, wilting) or a broken heater."""
    g = s.get("garden")
    f = (g or {}).get("plant")
    if not f:
        return False
    return critical(f, g, night=True) or bool(f["machines"]["heater"]["fault"] and f["temp"] < 12)


def thought(robot):
    g = robot.s.get("garden") or {}
    f = g.get("plant")
    j = (f or {}).get("job") or {}
    lines = THOUGHTS.get(j.get("task")) if j.get("task") != "tend" or robot.rng.random() < 0.3 else None
    if not lines:
        return None
    m = MACHINES.get(j.get("machine"), ("machine",))[0]
    return robot.rng.choice(lines).format(m=m, o2=round(f["o2"], 1))


def _status(f, k):
    m = f["machines"][k]
    if m["fault"]:
        return "fault"
    if not m["on"]:
        return "off"
    if k == "heater":
        return "running" if f["heat_on"] else "standby"
    if k == "lights":
        return "running" if f["lights_on"] else "standby"
    if k == "oxygen":
        return "running" if f["o2_store"] < 100 and f["water"] > 5 else "standby"
    if k == "water":
        return "running" if f["ice"] > 0 else "standby"
    return "running"


def _reading(f, k):
    if k == "solar":
        return "battery %d%%, panels %s, hydrogen for the fuel cell %d%%%s" % (
            f["battery"], "dusty" if f["dust"] > 45 else "clean", f.get("h2", 0), ", fuel cell ON" if f.get("fuel_cell") else "")
    if k == "oxygen":
        return "air %.1f%% oxygen, tanks %d%%" % (f["o2"], f["o2_store"])
    if k == "air":
        return "CO2 %d ppm, humidity %d%%" % (f["co2"], f["humidity"])
    if k == "water":
        return "tank %d L, ice hopper %d kg" % (f["water"], f["ice"])
    if k == "irrigation":
        return "nutrients %d%%" % f["nutrients"]
    if k == "heater":
        return "inside %.0f C, outside %.0f C" % (f["temp"], f["out_temp"])
    if k == "lights":
        return "on" if f["lights_on"] else "off (sunlight)"
    if k == "hull":
        return "%.0f kPa" % f["pressure"]
    return ""


def public(s, t):
    g = s.get("garden")
    f = (g or {}).get("plant")
    if not f:
        return None
    j = f.get("job") or {}
    doing = ""
    if s.get("action") == "garden" and j:
        w = TASK_WORDS.get(j["task"], "")
        doing = w % MACHINES[j["machine"]][0] if "%s" in w else w
    return {
        "machines": [{"key": k, "name": MACHINES[k][0], "does": MACHINES[k][1], "status": _status(f, k),
                      "fault": f["machines"][k]["fault"] or "", "wear": round(f["machines"][k]["wear"]),
                      "reading": _reading(f, k)} for k in ORDER],
        "readings": {"temp": round(f["temp"], 1), "out_temp": round(f["out_temp"]), "o2": round(f["o2"], 1),
                     "co2": int(f["co2"]), "humidity": int(f["humidity"]), "pressure": round(f["pressure"], 1),
                     "battery": int(f["battery"]), "water": int(f["water"]), "ice": int(f["ice"]),
                     "nutrients": int(f["nutrients"]), "o2_store": int(f["o2_store"]), "dust": int(f["dust"]),
                     "h2": int(f.get("h2", 0))},
        "fuel_cell": bool(f.get("fuel_cell")), "hunker": bool(f.get("hunker")),
        "tank_max": C("GH_TANK", 250.0), "hopper_max": C("GH_HOPPER", 80.0),
        "heat_on": bool(f["heat_on"] and works(f, "heater")), "lights_on": bool(f["lights_on"]),
        "alarms": list(f.get("alarms") or []),
        "job": {"task": j.get("task", ""), "machine": j.get("machine", ""), "left": j.get("left", 0), "place": j.get("machine") or TASK_PLACE.get(j.get("task"), "beds"),
                "words": doing} if doing else None,
        "log": [dict(x) for x in (f.get("log") or [])[-5:]],
        "fixed": f["fixed"], "faults": f["faults"],
    }
