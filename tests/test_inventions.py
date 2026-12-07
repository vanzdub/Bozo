"""His own inventions (added 2026-12-07): ideas from what he really knows, built at the workshop,
growing slowly from little scrap models to a simulator. No network."""
import json
import os
import random
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot import config, inventions, workshop
from tests.test_robot import T0, make, teach

DAY = 86400


def taught(*facts):
    st, r, t = make()
    for i, f in enumerate(facts):
        teach(t, f, who="v%d" % i, now=T0 + i)
    r.rng = random.Random(5)
    return st, r, t


class Ideas(unittest.TestCase):
    def test_no_ideas_before_he_knows_anything(self):
        _, r, _ = make()
        self.assertIsNone(inventions.new_idea(r, T0))

    def test_ideas_come_from_checked_lessons_and_say_why(self):
        _, r, _ = taught("A dog is a mammal", "A cat is a mammal")
        idea = inventions.new_idea(r, T0)
        self.assertIsNotNone(idea)
        self.assertEqual(idea["kind"], "model")
        self.assertIn(idea["from"][0]["name"].lower(), ("dog", "cat"))
        self.assertIn("taught me about", idea["from"][0]["why"])
        self.assertIn(idea["from"][0]["name"].lower(), idea["name"].lower())

    def test_false_lessons_and_opinions_are_not_used(self):
        _, r, _ = taught("A dog is a horse", "I think cats are the best")
        self.assertIsNone(inventions.new_idea(r, T0))

    def test_real_people_are_left_out(self):
        _, r, _ = taught("Albert Einstein was born in Germany")
        for _ in range(10):
            idea = inventions.new_idea(r, T0)
            self.assertTrue(idea is None or "einstein" not in idea["name"].lower())

    def test_bigger_kinds_need_more_ingredients(self):
        _, r, _ = taught("A dog is a mammal", "A cat is a mammal", "Paris is the capital of France")
        v = inventions.st(r.s)
        v["level"] = 2            # gadgets mix two things
        idea = inventions.new_idea(r, T0)
        self.assertEqual(len(idea["from"]), 2)
        v["level"] = 6            # a simulator needs three
        self.assertEqual(len(inventions.new_idea(r, T0)["from"]), 3)


class Slow(unittest.TestCase):
    def _clever(self, r):
        v = inventions.st(r.s)
        v["know"] = {"topics": 10000, "pages": 10000, "read": 10, "at": T0}
        v["raised_at"] = T0 - 400 * DAY
        return v

    def test_one_step_at_a_time_and_only_with_practice(self):
        _, r, _ = make()
        v = self._clever(r)
        with mock.patch.object(inventions, "measure", lambda robot, t: v["know"]):    # pretend he knows everything
            inventions.nightly(r, T0)
            self.assertEqual(v["level"], 0)                 # knows a lot, but hasn't practised
            v["at_level"] = config.INV_PRACTICE
            inventions.nightly(r, T0)
            self.assertEqual(v["level"], 1)
            v["at_level"] = config.INV_PRACTICE
            for d in range(1, config.INV_LEVEL_GAP_DAYS):   # practised again, but too soon
                inventions.nightly(r, T0 + d * DAY)
            self.assertEqual(v["level"], 1)
            inventions.nightly(r, T0 + config.INV_LEVEL_GAP_DAYS * DAY)
            self.assertEqual(v["level"], 2)

    def test_practice_alone_is_not_enough(self):
        _, r, _ = make()
        v = inventions.st(r.s)
        v["at_level"], v["raised_at"] = 50, T0 - 400 * DAY
        inventions.nightly(r, T0)                      # knows nothing: stays on little models
        self.assertEqual(v["level"], 0)
        self.assertIn("taught more things", inventions.public(r.s)["hint"])

    def test_the_page_shows_words_not_numbers(self):
        _, r, _ = make()
        hint = inventions.public(r.s)["hint"]
        self.assertFalse(any(c.isdigit() for c in hint))


class AtTheBench(unittest.TestCase):
    def test_takes_turns_with_the_fixed_projects_and_takes_days(self):
        _, r, _ = taught("A dog is a mammal", "A cat is a mammal")
        r.s["born_at"] = r.s["life_since"] = T0 - 30 * DAY
        inventions.nightly(r, T0)
        w = workshop.st(r.s)
        w["found"], w["scrap"], w["built"] = True, 10, ["swing"]
        inventions.st(r.s)["turn"] = "own"            # he just finished the swing
        day0 = T0 - (T0 % DAY) + 9 * 3600
        days, outcome = 0, None
        while outcome is None and days < 20:
            t = day0 + days * DAY
            for h in range(4):
                tt = t + h * 3 * 3600
                if workshop.can_work(r.s, tt):
                    r.s["action"] = "workshop"
                    workshop.start(r, tt)
                    self.assertIsNone(w["current"])    # his own idea, not the wind chime
                    for _ in range(60):
                        workshop.step(r, tt, 1)
                    workshop.finish(r, tt)
                    if inventions.st(r.s)["n"]:
                        outcome = inventions.st(r.s)["made"][-1]["outcome"]
                        break
            days += 1
        self.assertIn(outcome, ("works", "wobbly", "flop"))
        self.assertGreaterEqual(days, inventions.KINDS[0][3] // config.WORKSHOP_MIN_PER_DAY)
        self.assertEqual(inventions.st(r.s)["turn"], "fixed")    # next: back to the wind chime
        self.assertEqual(w["scrap"], 10 - inventions.KINDS[0][4])
        workshop.start(r, day0 + days * DAY)
        self.assertEqual(w["current"]["key"], "windchime")
        json.dumps(workshop.public(r.s, T0))

    def test_never_touches_fuel_or_memories(self):
        st, r, _ = taught("A dog is a mammal")
        stocks, n = dict(r.s["stocks"]), st.count_memories()
        w = workshop.st(r.s)
        w["found"], w["scrap"] = True, 14
        inventions.st(r.s)["turn"] = "own"
        inventions.start(r, T0, w)
        inventions.work(r.s, 10000)
        inventions.finish(r, T0 + DAY)
        self.assertEqual(r.s["stocks"], stocks)
        self.assertEqual(st.count_memories(), n)


if __name__ == "__main__":
    unittest.main()
