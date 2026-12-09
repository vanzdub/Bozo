"""Weather and seasons, dreams told in the morning, the garden, wear by part and the Fix-It Booth,
his neighbour, and his little habits (added 2026-12-04). No network."""
import calendar, os, random, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot import body, config, dreams, fixit, fuel, garden, mars, neighbour, quirks, weather
from robot.chat import Chat
from robot.engine import day_key
from tests.test_robot import T0, make


def utc(d):
    return calendar.timegm(time.strptime(d, "%Y-%m-%d"))


class Seasons(unittest.TestCase):
    def test_solar_longitude_matches_the_start_of_mars_years(self):
        for d in ("2022-12-26", "2024-11-12"):         # Ls 0: start of Mars Years 37 and 38
            ls = mars.solar_longitude(utc(d) + 86400)
            self.assertTrue(ls < 1.5 or ls > 358.5, (d, ls))
        self.assertEqual(mars.mars_year(utc("2026-12-04")), 39)

    def test_southern_seasons_follow_ls(self):
        self.assertLess(config.MARS_LATITUDE, 0)
        self.assertEqual(weather.season_at(utc("2026-12-04"))["name"], "autumn")      # Ls about 31
        self.assertEqual(weather.season_at(utc("2027-06-20"))["name"], "winter")      # Ls about 120
        self.assertEqual(weather.season_at(utc("2028-04-01"))["name"], "summer")      # Ls about 282

    def test_weather_is_the_same_for_everyone_and_wintry_in_winter(self):
        self.assertEqual(weather.for_day("2027-07-01"), weather.for_day("2027-07-01"))
        def frosty(start, n=120):
            days = [time.strftime("%Y-%m-%d", time.gmtime(utc(start) + i * 86400)) for i in range(n)]
            return sum(weather.for_day(d)["frost"] for d in days)
        self.assertGreater(frosty("2027-07-01"), 3 * frosty("2028-04-01"))     # winter vs summer
        never_rain = {weather.for_day(time.strftime("%Y-%m-%d", time.gmtime(utc("2027-01-01") + i * 86400)))["sky"]
                      for i in range(400)}
        self.assertLessEqual(never_rain, set(weather.SKY_WORDS))

    def test_fog_keeps_him_in_and_frost_tempts_him_out(self):
        st, r, t = make()
        v = {"key": "fog", "sky": "clear", "fog": True, "frost": False, "flurry": False, "sunset": False,
             "phase": "day", "temp": -30, "season": "autumn", "part": "mid", "cold": 0.4}
        orig = weather.now_view
        try:
            weather.now_view = lambda now, w=None: dict(v)
            sc = {"wander": 0.5, "draw": 0.5}
            weather.adjust(sc, T0, r.s)
            self.assertLess(sc["wander"], sc["draw"])
            v.update(fog=False, frost=True, key="frost")
            sc = {"wander": 0.5, "draw": 0.5}
            self.assertEqual(weather.adjust(sc, T0, r.s), "frost")
            self.assertGreater(sc["wander"], sc["draw"])
            # a wander on a frosty morning builds one frostbot, once a day
            r.s["action"] = "wander"
            self.assertTrue(weather.build_frostbot(r, T0))
            self.assertIsNone(weather.build_frostbot(r, T0 + 60))
            self.assertIn("frostbot", r.store.recent_events(1)[0]["text"])
        finally:
            weather.now_view = orig

    def test_storms_are_likelier_in_dust_season(self):
        rng = random.Random(3)
        def count(mult):
            return sum(1 for _ in range(200000) if mars.maybe_storm(rng, 10, mult))
        self.assertGreater(count(config.STORM_SEASON["summer"]), 2 * count(config.STORM_SEASON["winter"]))


class Dreams(unittest.TestCase):
    def test_dream_uses_todays_memories_and_he_tells_it_in_the_morning(self):
        st, r, t = make()
        old = st.add_memory(dict(kind="fact", verdict="confirmed", text="an old thing", topic="old", normalized="",
                                 fingerprint="", confidence=1, base_strength=1, half_life_days=180, hl_mult=1,
                                 created_at=T0 - 20 * 86400, last_recalled_at=T0 - 20 * 86400, racked_at=T0 - 20 * 86400,
                                 teacher_name="", teacher_hash="", sources=[], facts=[], note="", links=[], teachers=[], fuel=0))
        for topic in ("whale", "violin"):
            st.add_memory(dict(kind="fact", verdict="confirmed", text="a " + topic, topic=topic, normalized="",
                               fingerprint="", confidence=1, base_strength=1, half_life_days=180, hl_mult=1,
                               created_at=T0, last_recalled_at=T0, racked_at=T0, teacher_name="", teacher_hash="",
                               sources=[], facts=[], note="", links=[], teachers=[], fuel=0))
        night = T0 + 9 * 3600
        stocks = dict(r.s["stocks"])
        mid = r.dream(night)
        self.assertTrue(mid)
        d = r.s["dream_last"]
        self.assertTrue(d["today"])
        self.assertIn("whale", d["text"])
        self.assertIn("violin", d["text"])
        self.assertNotIn(" old ", " " + d["text"] + " ")
        self.assertEqual(r.s["stocks"], stocks)            # no fuel from dreams
        self.assertEqual(st.memory(mid)["fuel"], 0)
        morning = T0 + 17 * 3600 + 3600                   # about 8 the next morning (T0 is an afternoon)
        r.s["action"] = "recharge"
        line = dreams.morning(r, morning)
        self.assertIn(d["text"], line)
        self.assertIsNone(dreams.morning(r, morning + 60))   # only once
        self.assertIn("told my dream", st.recent_events(1)[0]["text"])
        self.assertTrue(dreams.tell_line(r.s, morning).startswith("I had a dream last night."))
        self.assertTrue(st.memory(old))

    def test_old_dreams_hidden_once(self):
        st, r, t = make()
        base = dict(kind="dream", verdict="dream", topic="dream", normalized="", fingerprint="", confidence=0,
                    base_strength=1, half_life_days=21, hl_mult=1, created_at=T0, last_recalled_at=T0, racked_at=T0,
                    teacher_name="", teacher_hash="", sources=[], facts=[], note="", links=[], teachers=[], fuel=0)
        old = st.add_memory(dict(base, text="a show for reduced", drawing={"v": 1, "objects": []}))
        new = st.add_memory(dict(base, text="a dog and bees", drawing={"v": 4, "objects": []}))
        r.s["dream_journal"] = [{"id": old, "text": "x", "at": T0}, {"id": new, "text": "y", "at": T0}]
        r.s["dream_last"] = {"id": old, "text": "x", "at": T0}
        r.s.pop("old_dreams_hidden", None)
        self.assertEqual(r.hide_old_dreams(), 1)
        self.assertEqual(st.memory(old)["hidden"], 1)
        self.assertEqual(st.memory(new)["hidden"], 0)
        self.assertEqual([j["id"] for j in r.s["dream_journal"]], [new])
        self.assertNotIn("dream_last", r.s)
        self.assertEqual(r.hide_old_dreams(), 0)

    def test_wording_varies(self):
        st, r, t = make()
        a, b = dreams.thing({"text": "a cat"}), dreams.thing({"text": "a moon"})
        texts = {dreams.compose(r, T0, a, b, "content")[1] for _ in range(60)}
        self.assertGreater(len(texts), 6)

    def test_dreams_are_about_things_he_can_picture(self):
        # the owner's example: "a show for reduced, and the whole audience was dog"
        self.assertIsNone(dreams.thing({"text": "Reduced means made smaller or less in size, amount, price."}))
        self.assertIsNone(dreams.thing({"text": "Sleep is a natural state of rest."}))
        self.assertIsNone(dreams.thing({"text": "hey how are you my good friend"}))
        self.assertEqual(dreams.thing({"text": 'Bee: "A bee is a flying insect that makes honey."'})["word"], "bee")
        self.assertEqual(dreams.thing({"text": "In meteorology, a cloud is an aerosol"})["word"], "cloud")
        self.assertEqual(dreams.thing({"text": "turtles are green"})["word"], "turtle")
        mj = dreams.thing({"text": "Michael Jackson, one of the best musician to exist"})
        self.assertEqual((mj["word"], mj["name"]), ("Michael Jackson", True))
        self.assertEqual(dreams.forms(dreams.thing({"text": "a dog is a mammal that barks"}))["many"], "dogs")
        self.assertEqual(dreams.forms(dreams.thing({"text": "an owl is a bird"}))["one"], "an owl")

    def test_a_dream_says_something_he_really_knows_and_draws_both_things(self):
        st, r, t = make()
        for text in ("a dog is a mammal that barks", "a bee is an insect that makes honey", "Reduced means smaller"):
            st.add_memory(dict(kind="fact", verdict="confirmed", text=text, topic=text.split()[1], normalized="",
                               fingerprint="", confidence=1, base_strength=1, half_life_days=180, hl_mult=1,
                               created_at=T0, last_recalled_at=T0, racked_at=T0, teacher_name="", teacher_hash="",
                               sources=[], facts=[], note="", links=[], teachers=[], fuel=0))
        for k in range(6):
            r.s.pop("dream_last", None)
            mid = r.dream(T0 + 9 * 3600 + k)
            text = st.memory(mid)["text"]
            self.assertNotIn("reduced", text.lower())
            self.assertTrue("barked the whole time" in text or "made honey" in text, text)
            shapes = {o["s"] for o in st.memory(mid)["drawing"]["objects"]}
            self.assertEqual(shapes, {"animal", "bug"})

    def test_chat_tells_the_dream(self):
        st, r, t = make()
        r.s["dream_last"] = {"id": 1, "text": "I dreamed cats and moons were dancing on Phobos.", "at": T0 - 3600, "told": True}
        reply = Chat(t).small_talk("what did you dream about?", T0)
        self.assertIn("dancing on Phobos", reply)


class Garden(unittest.TestCase):
    def test_starts_planted_grows_over_weeks_and_wilts_without_water(self):
        st, r, t = make()
        g = r.s["garden"]
        self.assertEqual(len(garden.plants(g)), config.GARDEN_POTS_START)
        p = g["pots"][0]
        p["kind"] = "radish"
        # watered every day: a radish flowers in about two weeks (spring growth, nights slower)
        t_ = T0
        for day in range(30):
            for _ in range(144):
                r.s["action"] = "recharge"
                garden.step(r, t_, 10, 8 <= (day * 24 + _ / 6) % 24 < 20, 0.0, "spring")
                t_ += 600
            for q in garden.plants(g):
                q["water"] = 100.0
            if p.get("bloomed_at"):
                break
        self.assertTrue(p.get("bloomed_at"))
        self.assertTrue(10 <= day <= 20, day)
        # neglected: it wilts and dies
        q = garden.plants(g)[-1]
        q["water"] = 0.0
        for _ in range(5 * 144):          # about five days with no water at all
            garden.step(r, t_, 10, True, 0.0, "spring")
            t_ += 600
        self.assertGreaterEqual(g["lost"], 1)

    def test_gardening_picks_plants_saves_seeds_and_replants(self):
        st, r, t = make()
        g = r.s["garden"]
        p = garden.plants(g)[0]
        p.update(growth=100.0, stage="flowering", bloomed_at=T0 - 6 * 86400)
        seeds = sum(g["seeds"].values())
        out = garden.finish(r, T0)
        self.assertIn("picked", [x[0] for x in out])
        self.assertIn("planted", [x[0] for x in out])
        self.assertEqual(g["picked"], 1)
        self.assertGreaterEqual(sum(g["seeds"].values()), seeds + 1)
        self.assertEqual(len(garden.plants(g)), len(g["pots"]))

    def test_thirsty_plants_pull_him_to_the_greenhouse_only_by_day(self):
        st, r, t = make()
        for p in garden.plants(r.s["garden"]):
            p["water"] = 5.0
        self.assertGreater(garden.score(r.s, T0, True, 0.0), 0.6)
        self.assertEqual(garden.score(r.s, T0, False, 0.0), -9)

    def test_skill_brings_more_pots(self):
        st, r, t = make()
        g = r.s["garden"]
        g["skill"] = config.GARDEN_POT_SKILL * 2 - 0.001
        r.s["action"] = "garden"
        garden.step(r, T0, 1, True, 0.0, "summer")      # one new pot at a time ...
        garden.step(r, T0 + 60, 1, True, 0.0, "summer")
        self.assertEqual(len(g["pots"]), config.GARDEN_POTS_START + 2)


class Parts(unittest.TestCase):
    def test_parts_wear_by_what_he_does(self):
        rates = body.part_rates("wander", 0)
        self.assertEqual(max(rates, key=rates.get), "treads")
        rates = body.part_rates("watch_sky", 0)
        self.assertEqual(max(rates, key=rates.get), "neck")
        self.assertGreater(body.part_rates("ponder", 0, frost=True)["plates"], body.part_rates("ponder", 0)["plates"])

    def test_oiling_a_squeaky_joint_without_spare_parts(self):
        st, r, t = make()
        r.s.update(parts=0, action="tinker", left=1)
        r.s["parts_wear"] = body.fresh_parts(20.0)
        r.s["parts_wear"]["neck"] = 60.0
        r._finish(T0)
        self.assertAlmostEqual(r.s["parts_wear"]["neck"], 60 - config.OIL_FIX)
        self.assertIn("oiled my neck joint", st.recent_events(1)[0]["text"])

    def test_fixit_booth_costs_coins_and_fixes_the_worst_part(self):
        st, r, t = make()
        r.s["parts_wear"] = body.fresh_parts(30.0)
        r.s["parts_wear"]["plates"] = 80.0
        noon = T0 - (T0 % 86400) + 12 * 3600 - time.localtime(T0).tm_gmtoff
        r.s["coins"] = 2
        self.assertEqual(fixit.score(r.s, noon), -9)           # can't pay
        r.s["coins"] = 9
        self.assertGreater(fixit.score(r.s, noon), 0.5)
        stocks = dict(r.s["stocks"])
        fixit.visit(r, noon)
        fixit.finish(r, noon + 1800)
        self.assertEqual(r.s["coins"], 9 - config.SHOP_PRICE)
        self.assertAlmostEqual(r.s["parts_wear"]["plates"], 80 - config.SHOP_FIX_PART)
        self.assertAlmostEqual(r.s["parts_wear"]["arm"], 30 - config.SHOP_FIX_ALL)
        self.assertEqual(r.s["stocks"], stocks)
        self.assertEqual(fixit.score(r.s, noon + 3600), -9)    # not again so soon

    def test_old_robots_get_parts_from_their_wear(self):
        st, r, t = make()
        r.s.pop("parts_wear")
        r.s["wear"] = 42.0
        r.save()
        from robot.engine import Robot
        r2 = Robot(st, now=T0)
        self.assertEqual(set(r2.s["parts_wear"]), set(body.BODY_PARTS))
        self.assertAlmostEqual(r2.s["parts_wear"]["arm"], 42.0)


class Neighbour(unittest.TestCase):
    def test_they_meet_on_his_second_day_then_visit_and_become_friends(self):
        st, r, t = make()
        r.rng = random.Random(5)
        n = r.s["neighbour"]
        self.assertIsNone(neighbour.public(r.s, T0))
        tt = T0
        while not n["met"] and tt < T0 + 4 * 86400:
            tt += 600
            neighbour.step(r, tt, 10, False, True, 0.0)
        self.assertTrue(n["met"])
        self.assertGreaterEqual(tt - T0, 86400 * (config.NEIGHBOUR_MEET_DAY - 1) - 86400)
        f0 = n["friend"]
        for i in range(30):
            neighbour._together(r, tt + i * 86400, host=bool(i % 2))
        self.assertGreater(n["friend"], f0 + 20)
        self.assertLessEqual(n["friend"], 100)
        self.assertGreater(n["arguments"], 0)
        self.assertEqual(n["made_up"], n["arguments"] - (1 if n.get("sore") else 0))

    def test_visit_scores_with_loneliness_and_never_at_night(self):
        st, r, t = make()
        r.s["neighbour"]["met"] = True
        r.s["loneliness"] = 90
        hi = neighbour.score(r.s, T0, False, 0.0)
        r.s["loneliness"] = 10
        self.assertGreater(hi, neighbour.score(r.s, T0, False, 0.0))
        self.assertEqual(neighbour.score(r.s, T0, True, 0.0), -9)
        self.assertEqual(neighbour.score(r.s, T0, False, 0.8), -9)

    def test_weather_bet_is_settled_by_the_weather(self):
        st, r, t = make()
        n = r.s["neighbour"]
        n["met"] = True
        tomorrow = day_key(T0 + 86400)
        real = weather.for_day(tomorrow)["sky"]
        other = next(k for k in weather.SKY_WORDS if k != real)
        n["bet"] = {"day": tomorrow, "his": other, "hers": real}
        n["day"] = day_key(T0)
        neighbour._new_day(r, T0 + 86400)
        self.assertIn("right about the weather", st.recent_events(1)[0]["text"])
        self.assertIsNone(n["bet"])


class LittleWays(unittest.TestCase):
    def test_a_mannerism_becomes_his_after_days_and_fades(self):
        st, r, t = make()
        q = r.s.setdefault("quirks", {"seen": {}, "mine": [], "now": None})
        q["seen"]["hum"] = [day_key(T0 - i * 86400) for i in range(config.QUIRK_DAYS)]
        quirks.review(r, T0)
        self.assertIn("hum", [m["key"] for m in q["mine"]])
        quirks.review(r, T0 + (config.QUIRK_FORGET_DAYS + 2) * 86400)
        self.assertNotIn("hum", [m["key"] for m in q["mine"]])

    def test_favourite_spot_and_morning_routine(self):
        st, r, t = make()
        r.s["fav"] = {"mins": {"watch_sky": 500, "draw": 100}, "spot": None}
        r.s["routine"] = {"firsts": [[day_key(T0 - i * 86400), "garden"] for i in range(6)], "action": None}
        quirks.review(r, T0)
        self.assertEqual(r.s["fav"]["spot"], "watch_sky")
        self.assertEqual(r.s["routine"]["action"], "garden")
        morning = T0 + 17 * 3600 + 3600
        pulls = quirks.pull(r.s, morning, "sleep")
        self.assertIn("garden", pulls)
        self.assertIn("watch_sky", pulls)

    def test_humming_happens_while_content_hands_busy(self):
        st, r, t = make()
        r.rng = random.Random(1)
        r.s.update(action="draw", battery=80, confusion=10, loneliness=10, curiosity=40)
        seen = set()
        for i in range(600):
            quirks.step(r, T0 + i * 60, 1)
            k = quirks.doing(r.s, T0 + i * 60)
            if k:
                seen.add(k)
        self.assertIn("hum", seen)


class LongRun(unittest.TestCase):
    def test_none_of_it_touches_fuel_and_needs_stay_in_range(self):
        st, r, t = make()
        r.rng = random.Random(2)
        tt = T0
        for _ in range(14 * 144):
            tt += 600
            r._step(tt, 10)
            for k in config.NEEDS:
                self.assertTrue(0 <= r.s[k] <= 100)
        self.assertEqual(sum(r.s["stocks"].values()), 0)      # nobody taught him anything: no fuel at all
        self.assertTrue(r.s["neighbour"]["met"])
        self.assertTrue(r.s.get("dream_journal") is not None or st.count_memories("kind='dream'") == 0)
        self.assertGreater(r.s["action_counts"].get("garden", 0), 0)


if __name__ == "__main__":
    unittest.main()
