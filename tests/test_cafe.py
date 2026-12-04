"""Tim Bolts, the coffee kiosk: research earns coins, coffee runs spend them. No network."""
import os, random, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot import cafe, config, diary, planner
from robot.engine import Robot, hour
from tests.test_robot import T0, make


def at_hour(h):
    """A time on T0's day (or the next) at hour h of his clock."""
    return T0 + ((h - hour(T0)) % 24) * 3600


class Coins(unittest.TestCase):
    def test_research_and_reading_earn_coins_with_a_daily_cap(self):
        _, r, _ = make()
        t = at_hour(10)
        self.assertEqual(cafe.earn(r, "research", t), config.COINS_RESEARCH)
        r.s["browse"] = {"pages": 4}
        self.assertEqual(cafe.earn(r, "browse", t), config.COINS_BROWSE + 2)
        self.assertEqual(cafe.earn(r, "wander", t), 0)
        for _ in range(10):
            cafe.earn(r, "research", t)
        self.assertEqual(r.s["coins"], config.COINS_PER_DAY)
        self.assertEqual(cafe.earn(r, "research", t + 86400), config.COINS_RESEARCH)   # a new day

    def test_coins_never_touch_fuel(self):
        _, r, _ = make()
        stocks = dict(r.s["stocks"])
        t = at_hour(10)
        for _ in range(5):
            cafe.earn(r, "research", t)
        cafe.visit(r, t)
        self.assertEqual(r.s["stocks"], stocks)

    def test_finishing_research_in_the_engine_pays(self):
        _, r, _ = make()
        t = at_hour(10)
        r.s.update(action="research", left=1)
        r._step(t, 1)
        self.assertEqual(r.s["coins"], config.COINS_RESEARCH)


class Kiosk(unittest.TestCase):
    def test_only_open_with_coins_and_not_too_often(self):
        _, r, _ = make()
        day, night = at_hour(12), at_hour(23)
        self.assertEqual(cafe.score(r.s, day), -9)                 # no coins yet
        r.s["coins"] = 20
        self.assertGreater(cafe.score(r.s, day), 0)
        self.assertEqual(cafe.score(r.s, night), -9)               # closed
        for _ in range(config.CAFE_VISITS_PER_DAY):
            cafe.visit(r, day)
        self.assertEqual(cafe.score(r.s, day), -9)                 # enough coffee for today

    def test_a_coffee_lifts_battery_and_spirits_and_is_logged(self):
        st, r, _ = make()
        t = at_hour(15)
        r.s.update(coins=10, battery=30, loneliness=70)
        r.rng = random.Random(1)
        order = cafe.visit(r, t)
        self.assertEqual(order[0], cafe.COFFEE)
        self.assertGreater(r.s["battery"], 30)
        self.assertLess(r.s["loneliness"], 70)
        self.assertLessEqual(r.s["coins"], 10 - config.COFFEE_PRICE)
        ev = st.recent_events(3)
        self.assertTrue(any(e["text"].startswith("went to Tim Bolts") for e in ev))
        text = diary.compose([{"type": "cafe", "text": ev[0]["text"]}], 3, "content", 10, False)
        self.assertIn("Tim Bolts", text)

    def test_low_battery_and_coins_put_a_coffee_on_the_menu(self):
        _, r, _ = make()
        t = at_hour(19.5)        # after the sun has gone, before closing: no charging, but coffee
        r.s.update(coins=12, battery=25, loneliness=60, action="ponder", streak=0)
        scores, _ = r.base_scores(t)
        self.assertIn("cafe", planner.menu(scores))
        self.assertIn("Tim Bolts", planner.PLACES["cafe"])
        self.assertTrue(planner.rule_why(r, "cafe", t, {}))

    def test_an_empty_card_makes_reading_more_tempting(self):
        _, r, _ = make()
        t = at_hour(11)
        r.s.update(coins=0)
        broke = r.base_scores(t)[0]
        r.s.update(coins=10)
        rich = r.base_scores(t)[0]
        self.assertAlmostEqual(broke["research"] - rich["research"], config.CAFE_SAVE_PULL)
        self.assertAlmostEqual(broke["browse"] - rich["browse"], config.CAFE_SAVE_PULL)

    def test_choosing_the_cafe_pays_and_sets_a_thought(self):
        _, r, _ = make()
        t = at_hour(19.5)
        r.s.update(coins=12, battery=20, loneliness=80, action="ponder", streak=3, work=[])
        r.rng = random.Random(3)
        for _ in range(30):
            r.choose(t)
            if r.s["action"] == "cafe":
                break
            r.s.update(coins=12, battery=20, loneliness=80, action="ponder", streak=3)
        self.assertEqual(r.s["action"], "cafe")
        self.assertLess(r.s["coins"], 12)
        self.assertTrue(r.s["thought"])

    def test_old_saves_get_an_empty_card(self):
        st, r, _ = make()
        del r.s["coins"]
        r.save()
        r2 = Robot(st, now=T0 + 60)
        self.assertEqual(r2.s["coins"], 0)
        self.assertEqual(cafe.public(r2.s, T0)["name"], "Tim Bolts")

    def test_a_long_life_stays_balanced(self):
        """Two simulated weeks, minute by minute in 10 minute chunks: he earns, he spends, nothing runs away."""
        _, r, _ = make()
        r.rng = random.Random(5)
        t = T0
        for _ in range(14 * 144):
            t += 600
            r._step(t, 10)
            self.assertTrue(0 <= r.s["coins"] <= config.COINS_MAX)
            for k in config.NEEDS:
                self.assertTrue(0 <= r.s[k] <= 100)
        self.assertGreater(r.s.get("coins_earned", 0), 0)
        self.assertGreater(r.s.get("cafe_visits", 0), 0)
        self.assertLessEqual(r.s["cafe_visits"], 14 * config.CAFE_VISITS_PER_DAY + 2)


if __name__ == "__main__":
    unittest.main()
