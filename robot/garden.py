"""His garden: a little greenhouse he built from spare panel glass (added 2026-12-04 at the owner's request).

Since 2026-12-05 the plants live in a real working greenhouse whose machines (power, oxygen, air,
water recovery, irrigation, heat, grow lights, the pressure hull) are in robot/greenhouse.py.

A hobby that grows slowly and visibly over weeks. He starts with two pots and
an old seed tin from his show trunk. Plants need water (a full pot dries out
in about two and a half days); a thirsty plant wilts and, left too long, dies.
Each kind takes its own number of days to flower (a radish about two weeks, a
sunflower five), faster in summer and slower in winter, slower in dust
storms and at night. A plant goes seed, sprout, seedling, leafy, budding,
flowering. After a few days in flower he picks it, saves its seeds and plants
something new. Gardening slowly builds his skill, which gives him more pots
(up to six) and plants that grow a little faster.

What it does to him: the `garden` action is scored by plain rules (thirsty
plants, an empty pot and seeds to plant, a little curiosity) and eases
curiosity, confusion and loneliness a little (he talks to his plants). Words
and pictures only: no fuel, no memories, no progress.
"""
from . import config

# kind: (name, plural, days to flower, what flowering looks like, colour for the 3D plant)
PLANTS = {
    "radish": ("radish", "radishes", 14, "pink radish tops poking out", "#d9506a"),
    "bean": ("bean", "beans", 18, "white bean flowers climbing a string", "#f0efe6"),
    "pea": ("pea", "peas", 20, "little purple pea flowers", "#8a5ab8"),
    "tomato": ("tomato", "tomatoes", 30, "tiny green tomatoes", "#e0452e"),
    "sunflower": ("sunflower", "sunflowers", 35, "a sunflower as big as his hand", "#f2c94c"),
    "cactus": ("cactus", "cacti", 45, "one pink flower on top", "#e889b8"),
    "moss": ("moss", "moss", 10, "a soft green carpet", "#4f9a4a"),
}
STAGES = [(0, "seed"), (8, "sprout"), (25, "seedling"), (50, "leafy"), (80, "budding"), (100, "flowering")]
SKILL_WORDS = [(0, "a beginner"), (15, "getting the hang of it"), (35, "a green-ish thumb"),
               (60, "a green thumb"), (85, "a master gardener")]
THOUGHTS = ["hello, plants. I brought water. and news.", "growing takes so long. I can wait. I'm good at waiting.",
            "{plant}, you're doing great.", "I read that plants like music. I'm humming.",
            "one more leaf than yesterday. I counted.", "the greenhouse smells of wet dust. I like it.",
            "careful... careful... there. watered."]


def fresh(t):
    return {"pots": [None] * config.GARDEN_POTS_START, "skill": 0.0, "seeds": {"radish": 2, "bean": 2, "sunflower": 1,
            "moss": 1}, "picked": 0, "lost": 0, "planted": 0, "since": t, "day": {}}


def ensure(robot, t):
    s = robot.s
    if not s.get("garden"):
        s["garden"] = fresh(t)
        robot.store.event(t, "garden", "I built a little greenhouse out of spare panel glass, and found an old seed "
                                       "tin in my show trunk. let's see if anything grows on Mars.")
        finish(robot, t)          # the first seeds go straight in
    return s["garden"]


def stage(growth):
    name = STAGES[0][1]
    for at, n in STAGES:
        if growth >= at:
            name = n
    return name


def skill_words(skill):
    w = SKILL_WORDS[0][1]
    for at, n in SKILL_WORDS:
        if skill >= at:
            w = n
    return w


def pots_for(skill):
    return min(config.GARDEN_POTS_MAX, config.GARDEN_POTS_START + int(skill // config.GARDEN_POT_SKILL))


def plants(g):
    return [p for p in g.get("pots") or [] if p]


def thirst(g):
    """0..1: how much his plants want water."""
    ps = plants(g)
    if not ps:
        return 0.0
    low = min(p["water"] for p in ps)
    return max(0.0, (config.GARDEN_THIRSTY + 25 - low) / (config.GARDEN_THIRSTY + 25))


def can_plant(g):
    return any(p is None for p in g["pots"]) and sum(g["seeds"].values()) > 0


def ready(g, t):
    return [p for p in plants(g) if p.get("bloomed_at") and t - p["bloomed_at"] > config.GARDEN_BLOOM_DAYS * 86400]


def score(s, t, daylight, storm):
    """How much the rules want to garden right now (-9 = not possible)."""
    g = s.get("garden")
    if not g:
        return -9
    from . import greenhouse
    if not daylight or storm > 0.6:
        # only a real emergency in the greenhouse (freezing, losing pressure) gets him out of bed
        # (in a thick storm by day, wilting plants count too: it's only a short walk)
        urgent = greenhouse.night_call(s, t) or (daylight and greenhouse.critical(g["plant"], g) if g.get("plant") else False)
        return config.GH_NIGHT_CALL if urgent else -9
    v = 0.04 + s["curiosity"] / 100 * 0.15 + thirst(g) * 0.75 + greenhouse.pull(s, t, daylight)
    if can_plant(g):
        v += 0.18
    if ready(g, t):
        v += 0.15
    return v


def step(robot, t, minutes, daylight, storm, season):
    """Every step: plants drink, grow, wilt or recover. While he gardens he waters them."""
    s = robot.s
    g = s.get("garden")
    if not g:
        return
    tending = s["action"] == "garden"
    # the greenhouse's machines (robot/greenhouse.py) set the light and how well the room suits them;
    # without them it's sunlight only, as before
    env = g.get("env") or {}
    light = env.get("light", 1.0 if daylight else 0.35)
    grow_k = config.GARDEN_SEASON.get(season, 1.0) * (1 - config.GARDEN_STORM_SLOW * storm) * light * env.get("k", 1.0)
    grow_k *= 1 + g["skill"] / 200.0
    for i, p in enumerate(g["pots"]):
        if not p:
            continue
        p["water"] = max(0.0, min(100.0, p["water"] + (config.GARDEN_WATERING if tending else config.GARDEN_WATER_DRY) * minutes))
        if p["water"] < config.GARDEN_WILT:
            p["health"] -= config.GARDEN_WILT_RATE * minutes
        elif p["water"] > config.GARDEN_THIRSTY:
            p["health"] = min(100.0, p["health"] + config.GARDEN_RECOVER * minutes)
        if p["health"] <= 0:
            g["pots"][i] = None
            g["lost"] += 1
            name = PLANTS[p["kind"]][0]
            robot.store.event(t, "garden", "my %s dried out and didn't make it. I should have watered it. I'm sorry, little %s."
                              % (name, name))
            s["loneliness"] = min(100.0, s["loneliness"] + 5)
            continue
        if p["water"] >= config.GARDEN_WILT and p["growth"] < 100:
            days = PLANTS[p["kind"]][2]
            # grows on average about 0.65 of full speed (nights are slow), so days are counted on that
            before = stage(p["growth"])
            p["growth"] = min(100.0, p["growth"] + 100.0 / (days * 1440 * 0.65) * grow_k * minutes * (p["health"] / 100))
            now = stage(p["growth"])
            if now != before:
                p["stage"] = now
                if now == "flowering":
                    p["bloomed_at"] = t
                    robot.store.event(t, "garden", "my %s is flowering! %s." % (PLANTS[p["kind"]][0], PLANTS[p["kind"]][3]))
                elif now in ("sprout", "budding"):
                    robot.store.event(t, "garden", "my %s %s." % (PLANTS[p["kind"]][0],
                                      "has sprouted! a tiny green loop in the dust" if now == "sprout" else "has buds on it"))
    if tending:
        g["skill"] = min(100.0, g["skill"] + config.GARDEN_SKILL * minutes)
        want = pots_for(g["skill"])
        if len(g["pots"]) < want:
            g["pots"].append(None)
            robot.store.event(t, "garden", "I'm getting better at this. I made room in the greenhouse for another pot.")


def _pick_seed(robot, g):
    have = [k for k, n in g["seeds"].items() if n > 0]
    if not have:
        return None
    growing = {p["kind"] for p in plants(g)}
    fresh_kinds = [k for k in have if k not in growing] or have
    return robot.rng.choice(fresh_kinds)


def finish(robot, t):
    """End of a gardening session: pick what's ready, plant empty pots."""
    s = robot.s
    g = s.get("garden")
    if not g:
        return []
    done = []
    for i, p in enumerate(g["pots"]):
        if p and p.get("bloomed_at") and t - p["bloomed_at"] > config.GARDEN_BLOOM_DAYS * 86400:
            kind = p["kind"]
            got = robot.rng.randint(2, 3)
            g["seeds"][kind] = min(config.GARDEN_SEEDS_MAX, g["seeds"].get(kind, 0) + got)
            if sum(g["seeds"].values()) > config.GARDEN_SEEDS_MAX:
                g["seeds"][kind] = max(1, g["seeds"][kind] - (sum(g["seeds"].values()) - config.GARDEN_SEEDS_MAX))
            g["picked"] += 1
            g["pots"][i] = None
            name, plural = PLANTS[kind][0], PLANTS[kind][1]
            line = robot.rng.choice([
                "picked my %s and saved %d seeds. I can't eat it, so I gave it a name." % (name, got),
                "my %s finished flowering. I kept %d seeds for next time." % (name, got),
                "harvest day! one %s, %d seeds. growing %s on Mars. who knew?" % (name, got, plural)])
            robot.store.event(t, "garden", line)
            done.append(("picked", kind))
    for i, p in enumerate(g["pots"]):
        if p is None:
            kind = _pick_seed(robot, g)
            if not kind:
                break
            g["seeds"][kind] -= 1
            if g["seeds"][kind] <= 0:
                del g["seeds"][kind]
            g["pots"][i] = {"kind": kind, "growth": 0.0, "water": 100.0, "health": 100.0, "planted_at": t,
                            "stage": "seed", "bloomed_at": None}
            g["planted"] += 1
            robot.store.event(t, "garden", "planted a %s seed in pot %d." % (PLANTS[kind][0], i + 1))
            done.append(("planted", kind))
    if not done:
        g["tended"] = g.get("tended", 0) + 1
    return done


def thought(robot):
    from . import greenhouse
    line = greenhouse.thought(robot)
    if line:
        return line
    g = robot.s.get("garden") or {}
    ps = plants(g)
    plant = PLANTS[robot.rng.choice(ps)["kind"]][0] if ps else "little seed"
    return robot.rng.choice(THOUGHTS).format(plant=plant)


def public(s, t):
    g = s.get("garden")
    if not g:
        return None
    pots = []
    for p in g["pots"]:
        if not p:
            pots.append({"kind": "", "name": "an empty pot", "stage": "empty", "growth": 0, "thirsty": False, "wilting": False})
            continue
        name = PLANTS[p["kind"]][0]
        pots.append({"kind": p["kind"], "name": name, "stage": stage(p["growth"]), "growth": round(p["growth"]),
                     "thirsty": p["water"] < config.GARDEN_THIRSTY, "wilting": p["water"] < config.GARDEN_WILT,
                     "health": round(p["health"]), "color": PLANTS[p["kind"]][4],
                     "days": int((t - p["planted_at"]) // 86400),
                     "bloom": PLANTS[p["kind"]][3] if p.get("bloomed_at") else ""})
    from . import greenhouse
    return {"pots": pots, "skill": skill_words(g["skill"]), "seeds": sum(g["seeds"].values()),
            "picked": g["picked"], "lost": g["lost"], "planted": g["planted"], "facility": greenhouse.public(s, t)}
