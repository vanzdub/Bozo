"""Bozo's life: needs, moods, choosing what to do, sleeping, dreaming, forgetting.

Everything runs on the clock value passed in (`now`, epoch seconds). The live
server passes the real time; sim.py passes a fake clock. advance(now) simply
lives through every minute since the last call, so how often it is called does
not change how fast he lives. Nobody can speed him up.
"""
import math
import random
import time

from . import beliefs, belongings, body, brain, cafe, character, computer, config, diary, drawing, dreams, fixit, fuel, garden, greenhouse, habits, letter, life, mars, mirror, moods, neighbour, notes, pet, planner, promises, questions, quirks, salvage, sketches, voice, wants, weather, whatson


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def local(now):
    return time.localtime(now)


def day_key(now):
    return time.strftime("%Y-%m-%d", local(now))


def hour(now):
    """Hour of his day: the computer's clock, or a Mars sol when BOZO_DAY=mars."""
    if config.DAY_CLOCK == "mars":
        return mars.mars_hour(now)
    t = local(now)
    return t.tm_hour + t.tm_min / 60.0


def is_night(now):
    h = hour(now)
    return h >= config.NIGHT_START_HOUR or h < config.NIGHT_END_HOUR


def is_daylight(now):
    """His solar panel works: a little longer in summer, shorter in winter (weather.py)."""
    h = hour(now)
    a, b = weather.daylight(now)
    return a <= h < b


def night_key(now):
    """The night belongs to the evening (or sol) it started on."""
    early = hour(now) < config.NIGHT_END_HOUR
    if config.DAY_CLOCK == "mars":
        return "sol-%d" % (mars.local_sol(now) - (1 if early else 0))
    return day_key(now - 86400) if early else day_key(now)


def strength(m, now):
    """How well a memory is remembered right now, 0..1."""
    hl = (m.get("half_life_days") or 5) * (m.get("hl_mult") or 1) * 86400
    last = m.get("last_recalled_at")
    if last is None:
        last = m.get("created_at", now)
    age = max(0.0, now - last)
    return min(1.0, m.get("base_strength") or 1.0) * 0.5 ** (age / hl)


def rack_state(m, now):
    """How a rack looks: 'fresh', 'fading', 'dusty' (empty shelf) or 'hidden'."""
    if m.get("hidden"):
        return "hidden"
    if m.get("forgotten_at"):
        if now - m["forgotten_at"] > config.FADE_DAYS * 86400:
            return "dusty"
        return "fading"
    return "fresh"


def new_state(now):
    return {
        "battery": 70.0, "curiosity": 80.0, "confusion": 20.0, "loneliness": 60.0,
        "action": "wander", "left": 5, "streak": 0, "topic": "",
        "thought": "...where am I? who am I? everything is red.",
        "last_ts": now, "born_at": now, "minutes": 0,
        "stocks": {s: 0.0 for s in config.STOCKS}, "drain_pending": 0.0,
        "last_night": "", "last_proud_at": 0, "last_visit_at": 0, "last_llm_thought": 0,
        "action_counts": {}, "needs_backup": False,
        "question": None, "asked": [], "question_cleared_at": 0, "work": [],
        "wear": 15.0, "parts": 1, "glitch": None, "last_glitch_event": 0,
        "storm": None,
        "why": "he just woke up and everything is new", "chosen_by": "rules", "plan": None,
        "wants": [], "habits": [], "belongings": [],
        "beliefs": beliefs.fresh(), "storm_starts": [],
        "pet": pet.fresh(now), "promises": [], "character": [], "char_days": {},
        "coins": 0, "cafe_day": None,
        "parts_wear": body.fresh_parts(15.0), "neighbour": neighbour.fresh(now),
    }


class Robot:
    def __init__(self, store, llm=None, rng=None, now=None):
        self.store = store
        self.llm = llm
        self.rng = rng or random.Random()
        now = now if now is not None else time.time()
        self.catching_up = False
        self.s = store.get("state") or new_state(now)
        old = bool(self.s.get("born_at")) and "pet" not in self.s
        had_parts = "parts_wear" in self.s
        for k, v in new_state(now).items():   # add fields from newer versions
            if k != "pet":
                self.s.setdefault(k, v)
        if not had_parts:     # older robots: every part starts as worn as he was overall
            self.s["parts_wear"] = body.fresh_parts(self.s.get("wear", 15.0))
        if "life_since" not in self.s:   # the 2026-12-06 features start today for a Bozo who was already running
            self.s["life_since"] = now if self.s.get("born_at", now) < now - 3600 else self.s.get("born_at", now)
        brain.started(self.s, now)       # his brain engine too (robot/brain.py)
        mirror.started(self.s, now)      # knowing himself starts today too, for a Bozo who was already running
        garden.ensure(self, now)
        if old or not self.s.get("pet"):
            self.s.pop("pet", None)
            pet.ensure(self, now)
        belongings.catch_up(self, now)
        self.redraw_old()
        self.hide_old_dreams()

    def hide_old_dreams(self):
        """Once (owner, 2026-12-09): dreams from before the dream fix made no sense; hide them and their journal."""
        if self.s.get("old_dreams_hidden"):
            return 0
        n = 0
        for m in self.store.memories("kind='dream' AND hidden=0", limit=100000):
            if (m.get("drawing") or {}).get("v", 1) < 4:
                self.store.update_memory(m["id"], hidden=1)
                n += 1
        gone = {m["id"] for m in self.store.memories("kind='dream' AND hidden=1", limit=100000)}
        self.s["dream_journal"] = [j for j in self.s.get("dream_journal") or [] if j.get("id") not in gone]
        if (self.s.get("dream_last") or {}).get("id") in gone:
            self.s.pop("dream_last", None)
        self.s["old_dreams_hidden"] = True
        self.store.put("state", self.s)
        return n

    def redraw_old(self):
        """Redraw pictures made by older drawing code, once (dreams keep their old look)."""
        if self.s.get("draw_version", 1) >= drawing.VERSION:
            return 0
        n = 0
        for m in self.store.memories("kind != 'dream'"):
            new = drawing.redraw(m)
            if new:
                self.store.update_memory(m["id"], drawing=new)
                n += 1
        self.s["draw_version"] = drawing.VERSION
        self.store.put("state", self.s)
        return n

    # ------------------------------------------------------------ derived
    def mood(self, now):
        return life.mood(self.s, now, self._base_mood(now))     # scared, or a grumpy day (robot/life.py)

    def _base_mood(self, now):
        s = self.s
        if is_night(now) and s["action"] == "sleep":
            return "sleepy"
        if s["battery"] < 20:
            return "drained"
        if s["confusion"] > 65:
            return "muddled"
        if now - s.get("last_proud_at", 0) < 900:
            return "proud"
        if s["loneliness"] > 75:
            return "lonely"
        if s["curiosity"] > 80:
            return "restless"
        if s["action"] == "watch_sky" or (s["loneliness"] > 55 and is_night(now)):
            return "wistful"
        return "content"

    def active_count(self):
        return self.store.count_memories(
            "forgotten_at IS NULL AND hidden=0 AND superseded_by IS NULL AND racked_at IS NOT NULL")

    def skill(self):
        return drawing.skill_for(self.active_count())

    # ------------------------------------------------------------ new lessons: work on them now
    def got_lesson(self, mid, topic, now):
        """A finished lesson: onto his workbench (or into line), and he starts at once."""
        work = self.s.setdefault("work", [])
        if mid in work or len(work) >= config.MAX_LINE:
            return
        work.append(mid)
        brain.lesson_arrived(self, mid, topic, now)     # a new lesson goes to the front of his mind
        if self.s["battery"] < config.WORK_MIN_BATTERY or (self.s["action"] == "sort_racks" and self.s.get("working")):
            return        # too drained to start, or already working through the bench
        self._start_work(now)

    def _start_work(self, now):
        s = self.s
        m = self.store.memory(s["work"][0])
        if s["action"] == "browse":
            computer.end_session(self, now)      # a lesson arrived: he leaves his computer for work
        s["action"], s["streak"], s["working"] = "sort_racks", 0, True
        s["sketch"] = None       # a half-done research drawing waits for next time
        s["why"], s["chosen_by"] = "a lesson arrived on his terminal", "rules"
        if is_night(now):
            wants.notice(self, "lamp", now, "I worked on lessons in the dark")
        s["left"] = self.rng.randint(*config.WORK_MINUTES)
        s["topic"] = (m or {}).get("topic") or s.get("topic", "")
        s["thought"] = self._thought("work", now)

    def workbench(self):
        """[(memory id, place)]: place 0..9 on the bench, 10+ waiting in line."""
        return [(mid, i) for i, mid in enumerate(self.s.get("work") or [])]

    # ------------------------------------------------------------ choosing
    def base_scores(self, now):
        """The rules' scores for every action (no random whims). Returns (scores, info)."""
        s = self.s
        b, cu, co, lo = s["battery"], s["curiosity"], s["confusion"], s["loneliness"]
        night, day = is_night(now), is_daylight(now)
        inbox = self.store.count_memories(
            "racked_at IS NULL AND kind NOT IN ('puzzle') AND verdict != 'pending' AND hidden=0 AND superseded_by IS NULL")
        queue = self.store.queue_len()
        have_mem = self.store.count_memories("forgotten_at IS NULL AND hidden=0") > 0
        scores = {
            "recharge": ((100 - b) / 100 * 1.9 + (0.25 if b < 30 else 0)) if day else -9,
            "sleep": (1.5 if night else -0.6) + (100 - b) / 100 * (0.5 if night else 0.2) + (0.6 if b < 8 and not day else 0),
            "sort_racks": 0.1 + co / 100 * 0.9 + min(inbox, 10) * 0.05,
            "draw": 0.05 + cu / 100 * 0.35 + (0.1 if have_mem or sketches.waiting(s) else -0.2)
                    + (config.SKETCH_DRAW_PULL if sketches.waiting(s) else 0),   # a page he read, to draw
            "research": 0.15 + cu / 100 * 0.6 + min(queue, 5) * 0.1 + cafe.saving_pull(s),
            # his own computer, for fun: stronger with an open question or a book he wished for
            "browse": (0.07 + cu / 100 * 0.55 + (0.1 if s.get("question") or any(
                w.get("key") == "book" and w.get("status") == "open" for w in s.get("wants") or []) else 0)
                + (config.PROMISE_BROWSE_PULL if promises.next_topic(s) else 0) + notes.pull(self, now)
                + cafe.saving_pull(s))
            if b >= config.BROWSE_MIN_BATTERY else -9,
            "ponder": (0.15 + co / 100 * 0.5) if have_mem else -9,
            "wander": 0.18 + cu / 100 * 0.6,
            "watch_sky": 0.1 + lo / 100 * 0.9 + (0.15 if night else 0),
            "tinker": 0.2 + (0.2 if 30 < b < 70 else 0)
                      + (s["wear"] / 100 * 0.8 if s["parts"] > 0 and s["wear"] > config.REPAIR_FROM else 0),
            # a coffee run to Tim Bolts, paid for with coins earned by research (robot/cafe.py)
            "cafe": cafe.score(s, now),
            # his greenhouse (robot/garden.py), his neighbour (robot/neighbour.py), the repair booth (robot/fixit.py)
            "garden": garden.score(s, now, day, self.storm_strength(now)),
            "visit": neighbour.score(s, now, night, self.storm_strength(now)),
            "repair_shop": fixit.score(s, now),
        }
        # shelter, explore, workshop, market (robot/life.py)
        life.scores(self, scores, now, night, day, self.storm_strength(now))
        if s["parts"] == 0 and body.squeaky_joint(s.get("parts_wear") or {}):
            scores["tinker"] += 0.04   # a squeaky joint he could oil at his bench
        pw_ = s.get("parts_wear") or {}
        if s["parts"] == 0 and (s["wear"] > 45 or (pw_ and max(pw_.values()) > 55)):
            scores["wander"] += 0.25   # go and look for spare parts
        if b < 10:  # nearly empty: only charge or rest
            for k in scores:
                if k not in ("recharge", "sleep"):
                    scores[k] -= 1.5
        learned = brain.pull(self, scores, now)        # a small lean toward what he has learned helps (robot/brain.py)
        habit = None
        for a in habits.current(s, hour(now)):     # habits pull a little at their time of day
            if scores.get(a, -9) > -1:
                scores[a] += config.HABIT_BONUS
                habit = a
        on = None
        for a, bonus in whatson.pull(now).items():    # something on today pulls a little too
            if scores.get(a, -9) > -1:
                scores[a] += bonus
                on = a
        sky = weather.adjust(scores, now, s)           # fog keeps him in, frost tempts him out, sunsets pull
        fav = routine = None
        for a, bonus in quirks.pull(s, now, s["action"]).items():   # his favourite spot, his morning routine
            if scores.get(a, -9) > -1:
                scores[a] += bonus
                if a == (s.get("routine") or {}).get("action") and quirks.first_choice(s, now, s["action"]):
                    routine = a
                else:
                    fav = a
        scores[s["action"]] -= 0.35 * (s["streak"] + 1)         # repetition bores him
        if night and s["action"] == "sleep" and b > 15:
            scores["sleep"] += 0.35 * (s["streak"] + 1)        # but sleep runs through the night
        return scores, {"night": night, "inbox": inbox, "queue": queue, "habit": habit, "whatson": on,
                        "weather": sky, "fav": fav, "routine": routine,
                        "learned": learned}

    def choose(self, now):
        s = self.s
        s["working"] = False
        if s.get("work") and s["battery"] >= config.WORK_MIN_BATTERY:
            self._start_work(now)
            s["action_counts"]["sort_racks"] = s["action_counts"].get("sort_racks", 0) + 1
            return
        scores, info = self.base_scores(now)
        planned = planner.next_planned(self, planner.menu(scores), now)
        if planned:      # the AI picked this from the rules' menu, and the world still allows it
            pick, why, by = planned[0], planned[1], "AI"
        else:
            for k in scores:
                scores[k] += self.rng.uniform(-0.1, 0.3)            # passing whims
            pick = max(scores, key=lambda a: scores[a])
            why, by = planner.rule_why(self, pick, now, info), "rules"
        s["streak"] = s["streak"] + 1 if pick == s["action"] else 0
        prev = s["action"]
        if s["action"] == "browse":
            computer.end_session(self, now)
        s["action"] = pick
        s["why"], s["chosen_by"] = why, by
        if by == "AI":
            s["ai_picks"] = s.get("ai_picks", 0) + 1
        lo_, hi_ = config.ACTIONS[pick]["dur"]
        s["left"] = self.rng.randint(lo_, hi_)
        s["topic"] = self._pick_topic()
        s["thought"] = self._thought(pick, now)
        brain.action_started(self, pick, now)
        if pick == "ponder":
            s["thought"] = brain.begin_ponder(self, now) or s["thought"]     # one memory reminds him of another
        if pick == "browse":
            computer.start_session(self, now)
        s["sketch"] = None
        if pick == "draw":
            sketches.start(self, now)
        if pick == "cafe":
            cafe.visit(self, now)
        if pick == "visit":
            neighbour.visit_start(self, now)
        if pick == "repair_shop":
            fixit.visit(self, now)
        life.start(self, pick, now)
        if pick == "garden":
            greenhouse.start(self, now)       # plan the shift: faults first, then chores, then the plants
            s["thought"] = greenhouse.thought(self) or s["thought"]
        if prev == "sleep" and pick != "sleep" and not is_night(now):
            quirks.observe_wake(self, now, prev, pick)
            dreams.morning(self, now)        # good morning: he tells last night's dream
        s["action_counts"][pick] = s["action_counts"].get(pick, 0) + 1
        if pick in ("ponder", "watch_sky", "wander", "research", "browse"):
            self.maybe_ask(now)

    def maybe_plan(self, now):
        """With an AI key: shortly before his next choice, let the model pick from the rules' menu."""
        if planner.wants_plan(self, now):
            return planner.make_plan(self, now)
        return None

    def _pick_topic(self):
        on_mind = brain.topic(self)
        if on_mind:
            return on_mind
        rows = self.store.memories("forgotten_at IS NULL AND hidden=0 AND kind != 'puzzle' AND superseded_by IS NULL",
                                   order="RANDOM()", limit=1)
        return rows[0]["topic"] if rows else ""

    def _thought(self, action, now):
        line = voice.thought(self, action, now, self.s.get("topic"))
        if self.storm_strength(now) and self.rng.random() < 0.4:
            line = self.rng.choice(mars.STORM_THOUGHTS)
        elif action != "sleep" and self.rng.random() < 0.15:
            v = weather.now_view(now)
            if v["key"] in weather.THOUGHTS and v["key"] != "clear":
                line = self.rng.choice(weather.THOUGHTS[v["key"]])
            elif weather.coldness(now, v) > 0.5:
                line = self.rng.choice(weather.THOUGHTS["cold"])
        line = life.thought(self, line, now)       # scared, grumpy, and his own spelling
        static = fuel.world_effects(self.s["stocks"])["static"]
        if self.s["battery"] < 15 and self.rng.random() < static:
            line = line.replace(" ", " ..", 1) + " *bzzt*"
        g = self.glitching(now)
        if g:
            line = body.garble(line, g, self.rng)
        return line[:160]

    def glitching(self, now):
        g = self.s.get("glitch")
        return g["kind"] if g and now < g["until"] else None

    # ------------------------------------------------------------ living
    def advance(self, now):
        """Live through all the time since the last call."""
        s = self.s
        gap_min = (now - s["last_ts"]) / 60.0
        if gap_min < config.STEP_MINUTES:
            return 0
        if gap_min > 30:
            return self.catch_up(now)
        steps = int(gap_min // config.STEP_MINUTES)
        t = s["last_ts"]
        for _ in range(steps):
            t += config.STEP_MINUTES * 60
            self._step(t, config.STEP_MINUTES)
        s["last_ts"] = t
        return steps

    def catch_up(self, now):
        """While nobody ran him (computer off), he kept living, coarsely."""
        s = self.s
        start = s["last_ts"]
        gap = now - start
        detail = min(gap, config.CATCHUP_DETAIL_DAYS * 86400)
        chunk = config.CATCHUP_CHUNK_MIN
        t = now - detail
        if detail < gap:   # very long absence: one coarse jump for the oldest part
            for k, v in config.PASSIVE.items():
                s[k] = clamp(s[k] + v * (gap - detail) / 60.0)
        steps = 0
        self.catching_up = True
        try:
            while t + chunk * 60 <= now:
                t += chunk * 60
                self._step(t, chunk)
                steps += 1
        finally:
            self.catching_up = False
        s["last_ts"] = t
        hours = gap / 3600.0
        if hours >= 1:
            self.store.event(now, "away", "I was alone for about %s." % _human(gap))
            s["thought"] = "the lights were off for %s. I kept going." % _human(gap)
        return steps

    def _step(self, t, minutes):
        s = self.s
        for k, v in config.PASSIVE.items():
            s[k] += belongings.passive(s, k, v) * minutes
        if s["action"] == "sleep":
            s["battery"] += 0.05 * minutes   # sleeping saves most of the drain
            if s.get("storm"):
                s["battery"] += config.STORM_HUNKER * minutes   # deep power saving while the dust lasts
        self._weather(t, minutes)
        fx = config.ACTIONS[s["action"]]["fx"]
        if s["action"] == "recharge" and not is_daylight(t):
            fx = {}
        storm = self.storm_strength(t)
        wv = weather.now_view(t)
        if s["action"] == "recharge" and fx:
            fx = dict(fx)
            fx["battery"] = fx.get("battery", 0) * weather.solar(t, wv)    # grey or foggy: a little less sun
        if s["action"] == "watch_sky" and wv["sunset"] and not storm:
            fx = dict(fx)
            fx["loneliness"] = fx.get("loneliness", 0) * config.SUNSET_SKY     # he loves a blue sunset
        if storm and s["action"] in ("recharge", "watch_sky"):
            fx = dict(fx)
            if s["action"] == "recharge":
                fx["battery"] = fx.get("battery", 0) * mars.solar_factor(s["storm"])
            else:   # he can't see Earth through thick dust
                fx["loneliness"] = fx.get("loneliness", 0) * (1 - storm)
        fx = belongings.adjust_fx(s, s["action"], fx, is_night(t), storm)
        fx = life.adjust_fx(s, s["action"], fx)
        for k, v in fx.items():
            s[k] += v * minutes
        s["battery"] -= s["wear"] / 100 * config.WEAR_BATTERY_COST * minutes
        pw = s.setdefault("parts_wear", body.fresh_parts(s["wear"]))     # each part wears on its own
        rates = life.wear(s, body.part_rates(s["action"], fuel.level(s["stocks"].get("repairs", 0)), storm, wv["frost"]), storm)
        wf = belongings.wear_factor(s)
        for k, r in rates.items():
            pw[k] = clamp(pw.get(k, s["wear"]) + r * wf * minutes)
        s["wear"] = body.overall(pw)
        weather.step(self, t, minutes)
        for k in config.NEEDS:
            s[k] = clamp(s[k])
        self._maybe_glitch(t, minutes)
        pet.step(self, t, minutes, is_night(t), is_daylight(t), self.storm_strength(t))
        garden.step(self, t, minutes, is_daylight(t), self.storm_strength(t), wv["season"])
        greenhouse.step(self, t, minutes, is_daylight(t), self.storm_strength(t), wv["season"])
        neighbour.step(self, t, minutes, is_night(t), is_daylight(t), self.storm_strength(t))
        life.step(self, t, minutes, is_night(t), is_daylight(t), self.storm_strength(t))
        quirks.step(self, t, minutes)
        quirks.observe_place(self, t, minutes)
        habits.observe(s, t, s["action"], minutes, hour(t))
        character.observe(s, t, s["action"], minutes)
        whatson.step(self, t)
        brain.step(self, t, minutes)
        moods.track(self, t)
        wants.check(self, t)
        s["left"] -= minutes
        s["minutes"] += minutes
        if s["left"] <= 0:
            self._finish(t)
            self.choose(t)
        if is_night(t) and s["last_night"] != night_key(t):
            self.nightly(t)
        elif s["action"] != "sleep" and not is_night(t):
            dreams.morning(self, t)          # awake after a night with a dream: he tells it (once)

    def storm_strength(self, t):
        st = self.s.get("storm")
        return st["strength"] if st and t < st["until"] else 0.0

    def _weather(self, t, minutes):
        s = self.s
        st = s.get("storm")
        if st and t >= st["until"]:
            s["storm"] = None
            self.store.event(t, "storm", "the %s dust storm is over. the sun is back!" % st["kind"])
            life.storm_over(self, t, st["kind"])
        elif not st:
            new = mars.maybe_storm(self.rng, minutes, config.STORM_SEASON.get(weather.season_at(t)["name"], 1.0))
            if new:
                kind, strength, dur = new
                s["storm"] = {"kind": kind, "strength": round(strength, 2), "since": t, "until": t + dur * 60}
                s["storms"] = s.get("storms", 0) + 1
                s["storm_starts"] = (s.get("storm_starts") or [])[-19:] + [t]
                self.store.event(t, "storm", "a %s dust storm is coming. my solar panel will be weak." % kind)
                if kind != "local":
                    wants.notice(self, "panel_cover", t, "a %s dust storm covered my solar panel on sol %d" % (
                        kind, mars.sols_between(s.get("born_at", t), t) + 1))

    def _call_earth(self, t):
        """He sends a hello toward Earth. It takes minutes to get there; nobody answers (yet)."""
        sig = mars.earth_mars(t)
        if sig["conjunction"]:
            text = "tried to call Earth, but the Sun is in the way."
            wants.notice(self, "radio", t, "the Sun got between me and Earth and my radio couldn't get through")
        elif self.storm_strength(t) > 0.6:
            text = "tried to find Earth in the sky, but the dust is too thick."
            wants.notice(self, "telescope", t, "the dust was too thick to see Earth")
        else:
            text = "sent a hello toward Earth. it takes about %d minutes to get there." % round(sig["minutes"])
        self.s["calls"] = self.s.get("calls", 0) + 1
        if self.rng.random() < 0.5:   # don't fill the log with every call
            self.store.event(t, "call", text)
        return text

    def _maybe_glitch(self, t, minutes):
        s = self.s
        last = (s.get("glitch") or {}).get("until", 0)
        if t - last < config.GLITCH_COOLDOWN_MIN * 60 or \
                self.rng.random() >= body.glitch_chance(s["battery"], s["wear"], minutes):
            return None
        kind = self.rng.choice(body.GLITCHES)
        s["glitch"] = {"kind": kind, "until": t + self.rng.randint(*config.GLITCH_MINUTES) * 60}
        s["thought"] = body.garble(s["thought"], kind, self.rng)[:160]
        s["glitches"] = s.get("glitches", 0) + 1
        if t - s.get("last_glitch_event", 0) > config.GLITCH_EVENT_HOURS * 3600:
            s["last_glitch_event"] = t
            why = "low battery" if s["battery"] < config.GLITCH_BATTERY else "old parts"
            self.store.event(t, "glitch", "glitch: %s (%s)" % (body.GLITCH_WORDS[kind], why))
        return kind

    def _finish(self, t):
        a = self.s["action"]
        s = self.s
        brain.action_finished(self, a, t)     # did that help? (robot/brain.py)
        life.finish(self, a, t)       # finds, trips, projects, stars, signals (robot/life.py), before his own repairs
        if a == "wander":
            weather.build_frostbot(self, t)      # only on a frosty morning, once a day
        pw = s.setdefault("parts_wear", body.fresh_parts(s["wear"]))
        if a == "wander" and s["parts"] < config.MAX_PARTS and self.rng.random() < config.PART_FIND_CHANCE:
            s["parts"] += 1
            self.store.event(t, "part", "found a %s in the sand. spare parts: %d" % (
                self.rng.choice(body.PARTS), s["parts"]))
        elif a == "tinker" and s["parts"] > 0 and s["wear"] > config.REPAIR_FROM:
            s["parts"] -= 1
            k = body.worst(pw)
            body.fix(pw, k, config.REPAIR_FIX_PART, config.REPAIR_FIX_ALL)
            s["wear"] = body.overall(pw)
            s["repairs_done"] = s.get("repairs_done", 0) + 1
            self.store.event(t, "repair", "fixed %s with a spare part" % body.BODY_PARTS[k][0].replace("his ", "my "))
        elif a == "tinker" and body.squeaky_joint(pw):
            k = body.squeaky_joint(pw)
            body.fix(pw, k, config.OIL_FIX)
            s["wear"] = body.overall(pw)
            s["oilings"] = s.get("oilings", 0) + 1
            self.store.event(t, "repair", "oiled %s. %s" % (body.BODY_PARTS[k][0].replace("his ", "my "),
                                                            "less squeaky now." if k == "treads" else "it moves better now."))
        if a == "watch_sky":
            self._call_earth(t)
        salvage.find(self, a, t)
        cafe.earn(self, a, t)
        if a == "sort_racks" and s.get("working") and s.get("work"):
            mid = s["work"].pop(0)
            m = self.store.memory(mid)
            if m and not m.get("racked_at") and not m.get("hidden") and not m.get("superseded_by") \
                    and m["kind"] != "puzzle" and m["verdict"] != "pending":
                self.store.update_memory(mid, racked_at=t)
                self.store.event(t, "sort", "drew %s and put it on a rack" % m["topic"])
        elif a == "sort_racks":
            n = self.sort(t, limit=3)
            if n:
                self.store.event(t, "sort", "put %d new drawing%s on the racks" % (n, "s" if n > 1 else ""))
        elif a == "ponder":
            if not brain.finish_ponder(self, t):      # the memory his train of thought led to, or any memory
                self.recall_one(t)
        elif a == "draw" and s.get("sketch"):
            sketches.finish(self, t)
        elif a == "draw" and self.s.get("topic"):
            self.store.event(t, "draw", "doodled %s again" % self.s["topic"])
        elif a == "garden":
            garden.finish(self, t)
            greenhouse.finish(self, t)
        elif a == "repair_shop":
            fixit.finish(self, t)

    # ------------------------------------------------------------ memory work
    def recall_one(self, t):
        rows = self.store.memories("forgotten_at IS NULL AND hidden=0 AND kind NOT IN ('puzzle','dream') "
                                   "AND superseded_by IS NULL AND racked_at IS NOT NULL",
                                   order="RANDOM()", limit=1)
        if not rows:
            return None
        m = rows[0]
        self.reinforce(m, t, taught=False)
        return m

    def reinforce(self, m, t, taught):
        new_strength = min(1.0, strength(m, t) + (1.0 if taught else config.RECALL_BOOST))
        mult = (m.get("hl_mult") or 1) * (config.CONSOLIDATE_TAUGHT if taught else config.CONSOLIDATE_SELF)
        self.store.update_memory(m["id"], base_strength=new_strength, last_recalled_at=t,
                                 hl_mult=min(config.CONSOLIDATE_MAX, mult))

    def sort(self, t, limit=1000):
        """Put finished lessons on racks (one rack per genuinely new memory)."""
        rows = self.store.memories(
            "racked_at IS NULL AND verdict != 'pending' AND kind NOT IN ('puzzle') AND hidden=0 "
            "AND superseded_by IS NULL", order="id ASC", limit=limit)
        for m in rows:
            self.store.update_memory(m["id"], racked_at=t)
        return len(rows)

    def forget_sweep(self, t):
        """Memories that faded below the threshold are forgotten (kept, hidden)."""
        rows = self.store.memories("forgotten_at IS NULL AND kind != 'puzzle'", limit=100000)
        lost = 0
        for m in rows:
            if strength(m, t) < config.FORGET_BELOW:
                self.store.update_memory(m["id"], forgotten_at=t)
                self.s["drain_pending"] += m.get("fuel") or 0.0
                lost += 1
        # puzzles just quietly go away
        for m in self.store.memories("kind='puzzle' AND forgotten_at IS NULL", limit=10000):
            if strength(m, t) < config.FORGET_BELOW:
                self.store.update_memory(m["id"], forgotten_at=t)
        return lost

    def dream(self, t):
        """Tonight's dream, from today's memories when he can (robot/dreams.py). He tells it in the morning."""
        rows, from_today = dreams.day_memories(self, t)
        if len(rows) < 2:
            return None
        a, b = rows
        ta, tb = dreams.thing(a), dreams.thing(b)
        text, pattern, many = dreams.compose(self, t, ta, tb, self.mood(t))
        mid = self.store.add_memory({
            "kind": "dream", "verdict": "dream", "text": text, "topic": "dream",
            "normalized": "", "fingerprint": "", "confidence": 0, "base_strength": 1.0,
            "half_life_days": config.HALF_LIFE_DAYS["dream"], "hl_mult": 1, "created_at": t,
            "last_recalled_at": t, "racked_at": t, "teacher_name": "", "teacher_hash": "",
            "sources": [], "facts": ["mixed from: " + a["text"][:80], "and: " + b["text"][:80]],
            "note": "a dream", "links": [a["id"], b["id"]], "teachers": [], "fuel": 0,
        })
        spec = drawing.dream(mid, ta, tb, many, self.skill())
        self.store.update_memory(mid, drawing=spec)
        dreams.remember(self, t, mid, text, pattern, from_today)
        self.reinforce(a, t, taught=False)
        self.reinforce(b, t, taught=False)
        brain.dreamed(self, a["id"], b["id"], t)
        return mid

    def nightly(self, t):
        s = self.s
        s["last_night"] = night_key(t)
        sorted_n = self.sort(t)
        lost = self.forget_sweep(t)
        s["stocks"], s["drain_pending"] = fuel.drain(s["stocks"], s["drain_pending"], 1)
        d = self.dream(t)
        parts = []
        if sorted_n:
            parts.append("sorted %d lesson%s onto the racks" % (sorted_n, "s" if sorted_n > 1 else ""))
        if lost:
            parts.append("forgot %d thing%s" % (lost, "s" if lost > 1 else ""))
        if d:
            parts.append("had a strange dream")
        learned, dropped = habits.review(s, t)
        for line in learned:
            self.store.event(t, "habit", "I noticed something about myself: I " + line + ".")
        for line in dropped:
            self.store.event(t, "habit", "I don't really " + line.replace("usually ", "", 1) + " any more.")
        quirks.review(self, t)
        wants.review(self, t)
        beliefs.review(self, t)
        brain.nightly(self, t)
        promises.review(self, t)
        character.review(self, t)
        sol = mars.sols_between(s.get("born_at", t), t) + 1
        pet.nightly(self, t, sol)
        life.nightly(self, t)
        self.write_diary(t, lost, bool(d))
        letter.maybe_write(self, t, sol)
        self.store.event(t, "night", "night: " + (", ".join(parts) if parts else "a quiet night"))
        self.store.prune_events()
        s["needs_backup"] = True

    # ------------------------------------------------------------ questions for visitors
    def maybe_ask(self, t, force=False):
        """Think of something to ask visitors, if he has no fresh question."""
        s = self.s
        q = s.get("question")
        if q and not force and t - q.get("at", t) < config.QUESTION_HOURS * 3600:
            return None
        new = questions.pick(self.store, self.rng, s.get("asked") or [])
        if not new:
            return None
        if q:   # unanswered: he may come back to it later
            s["asked"] = (s.get("asked") or [])[-30:] + [q["topic"]]
            wants.notice(self, "book", t, 'nobody could tell me "%s"' % q["text"][:80], topic=q["topic"][:40])
        new["at"] = t
        s["question"] = new
        self.store.event(t, "wonder", "wondered: " + new["text"])
        return new

    def maybe_ask_idle(self, t):
        """With no open question for a while (or ever), he thinks of one."""
        s = self.s
        if not s.get("question") and t - s.get("question_cleared_at", 0) > config.QUESTION_PAUSE_MIN * 60:
            return self.maybe_ask(t)
        return None

    def question_answered(self, t, name):
        s = self.s
        q = s.get("question")
        if not q:
            return None
        s["asked"] = (s.get("asked") or [])[-30:] + [q["topic"]]
        s["question"] = None
        s["question_cleared_at"] = t
        for k, v in config.ANSWER_FX.items():
            s[k] = clamp(s[k] + v)
        self.store.event(t, "answered", "%s answered my question: %s" % (name or "a visitor", q["text"]))
        return q

    # ------------------------------------------------------------ the nightly diary
    def write_diary(self, t, lost=0, dreamed=False):
        s = self.s
        since = s.get("last_diary_at") or (t - 86400)
        evs = [e for e in self.store.events_since(since) if e["type"] != "diary"]
        sig = mars.earth_mars(t)
        sol = mars.sols_between(s.get("born_at", t), t) + 1
        arc = moods.arc_line(moods.arc([e for e in evs if e["type"] == "mood"]))
        text = diary.compose(evs, sol, self.mood(t), round(sig["minutes"]), sig["conjunction"], lost, dreamed, arc)
        by_ai = False
        if self.llm and self.llm.enabled and not self.catching_up:
            out = self.llm.ask(diary.llm_prompt(text), "speech", day_key(t), max_tokens=160, temperature=0.8)
            if out:
                from .safety import check_text
                out, _why = check_text(out, diary.MAX_CHARS)   # same filter as visitor text
                if out:
                    text, by_ai = out, True
        s["last_diary_at"] = t
        self.store.diary_add(t, sol, text, sig["minutes"], sig["conjunction"], by_ai)
        return text

    # ------------------------------------------------------------ visits
    def visited(self, t, verdict=None):
        s = self.s
        for k, v in config.VISIT_FX.items():
            s[k] = clamp(s[k] + v)
        for k, v in config.VERDICT_FX.get(verdict or "", {}).items():
            s[k] = clamp(s[k] + v)
        s["last_visit_at"] = t
        brain.visitor(self, t)
        if verdict == "contradicted":
            wants.notice(self, "dictionary", t, "someone taught me something that didn't check out")
        if verdict == "confirmed":
            s["last_proud_at"] = t

    def add_fuel(self, amount, text):
        fuel.route(self.s["stocks"], amount, text)

    # ------------------------------------------------------------ optional AI thought
    def maybe_llm_thought(self, now):
        if not self.llm or not self.llm.enabled:
            return
        if now - self.s.get("last_llm_thought", 0) < config.LLM_THOUGHT_EVERY_MIN * 60:
            return
        self.s["last_llm_thought"] = now
        mems = [m["topic"] for m in self.store.memories(
            "forgotten_at IS NULL AND hidden=0 AND kind IN ('fact','correction')", order="RANDOM()", limit=4)]
        prompt = (
            "You write one short line (max 18 words) of inner thought for Bozo, a fictional, "
            "broken old entertainment robot stranded on Mars who is slowly learning about Earth "
            "from visitors. Lowercase, gentle, a bit confused, no emojis, never claim to be "
            "conscious. Context as data: " + repr({
                "doing": self.s["action"], "mood": self.mood(now),
                "battery": round(self.s["battery"]), "things_he_knows": mems}))
        text = self.llm.ask(prompt, "speech", day_key(now), max_tokens=50, temperature=0.9)
        if text:
            from .safety import check_research_text
            text = check_research_text(text)[:160]
            if text:
                self.s["thought"] = text

    def save(self):
        self.store.put("state", self.s)


def _human(seconds):
    m = int(seconds // 60)
    if m < 90:
        return "%d minutes" % m
    h = m // 60
    if h < 48:
        return "%d hours" % h
    return "%d days" % (h // 24)
