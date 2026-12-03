"""Granted wants become objects in his world, each with one small effect. No network."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot import belongings, config, wants
from robot.engine import Robot
from tests.test_robot import T0, make


def give(r, key, t=T0, topic=""):
    w = wants.notice(r, key, t, "because", topic=topic)
    return wants.grant(r, w["id"], t + 60, "a note")


class Belongings(unittest.TestCase):
    def test_every_want_has_a_place_and_an_effect(self):
        self.assertEqual(set(belongings.THINGS), set(wants.CATALOGUE))

    def test_granting_puts_the_thing_in_his_world(self):
        _, r, _ = make()
        give(r, "telescope")
        b = r.s["belongings"][0]
        self.assertEqual(b["key"], "telescope")
        self.assertEqual(b["note"], "a note")
        self.assertEqual(belongings.admiring(r.s, T0 + 120), "telescope")       # he goes to look at it
        self.assertEqual(belongings.admiring(r.s, T0 + 60 + config.ADMIRE_MIN * 60 + 1), "")
        pub = belongings.public(r.s)[0]
        self.assertIn("sky", pub["where"])
        self.assertTrue(pub["does"])

    def test_let_go_wants_make_nothing(self):
        _, r, _ = make()
        w = wants.notice(r, "lamp", T0, "because")
        wants.let_go(r, w["id"], T0 + 60)
        self.assertEqual(r.s["belongings"], [])

    def test_no_fuel_or_progress_from_things(self):
        _, r, _ = make()
        stocks = dict(r.s["stocks"])
        for k in wants.CATALOGUE:
            give(r, k, topic="volcanoes")
        self.assertEqual(r.s["stocks"], stocks)

    def test_parts_box_brings_parts_once(self):
        _, r, _ = make()
        r.s["parts"] = 0
        give(r, "parts_box")
        self.assertEqual(r.s["parts"], config.PARTS_BOX_PARTS)

    def test_books_stack_up_with_their_topics(self):
        _, r, _ = make()
        give(r, "book", T0, topic="volcanoes")
        give(r, "book", T0 + 1000, topic="whales")
        self.assertEqual([b.get("topic") for b in r.s["belongings"]], ["volcanoes", "whales"])
        self.assertEqual(belongings.books(r.s), 2)

    def test_lots_of_books_never_push_out_other_things(self):
        _, r, _ = make()
        give(r, "lamp")
        for i in range(config.BOOKS_KEEP + 5):
            give(r, "book", T0 + 1000 * (i + 1), topic="topic %d" % i)
        keys = [b["key"] for b in r.s["belongings"]]
        self.assertIn("lamp", keys)
        self.assertEqual(keys.count("book"), config.BOOKS_KEEP)
        self.assertEqual(r.s["belongings"][-1]["topic"], "topic %d" % (config.BOOKS_KEEP + 4))

    def test_effects_are_small_and_only_help_what_already_helps(self):
        _, r, _ = make()
        fx = config.ACTIONS["ponder"]["fx"]
        self.assertEqual(belongings.adjust_fx(r.s, "ponder", fx, False, 0), fx)
        give(r, "dictionary")
        new = belongings.adjust_fx(r.s, "ponder", fx, False, 0)
        self.assertAlmostEqual(new["confusion"], fx["confusion"] * config.DICTIONARY_PONDER)
        self.assertEqual(new["curiosity"], fx["curiosity"])
        self.assertEqual(config.ACTIONS["ponder"]["fx"], fx)           # the table itself is untouched
        give(r, "lamp", T0 + 10)
        day = belongings.adjust_fx(r.s, "sort_racks", config.ACTIONS["sort_racks"]["fx"], False, 0)
        night = belongings.adjust_fx(r.s, "sort_racks", config.ACTIONS["sort_racks"]["fx"], True, 0)
        self.assertLess(night["confusion"], day["confusion"])
        give(r, "battery", T0 + 20)
        self.assertGreater(belongings.passive(r.s, "battery", -0.12), -0.12)
        give(r, "oil", T0 + 30)
        self.assertLess(belongings.wear_factor(r.s), 1)
        give(r, "shelf", T0 + 40)
        self.assertEqual(belongings.hoard_max(r.s), config.HOARD_MAX + config.SHELF_EXTRA)

    def test_panel_cover_helps_only_in_a_storm(self):
        _, r, _ = make()
        give(r, "panel_cover")
        fx = {"battery": 0.4}
        self.assertEqual(belongings.adjust_fx(r.s, "recharge", fx, False, 0)["battery"], 0.4)
        self.assertGreater(belongings.adjust_fx(r.s, "recharge", fx, False, 0.8)["battery"], 0.4)

    def test_old_grants_become_things_on_start(self):
        st, r, _ = make()
        w = wants.notice(r, "radio", T0, "because")
        w["status"], w["done_at"] = "granted", T0 + 60      # granted before belongings existed
        r.s["parts"] = 0
        st.put("state", r.s)
        r2 = Robot(st, now=T0 + 120)
        self.assertEqual([b["key"] for b in r2.s["belongings"]], ["radio"])
        self.assertEqual(belongings.admiring(r2.s, T0 + 130), "")          # no visit for an old gift
        Robot(st, now=T0 + 200)
        self.assertEqual(len(r2.s["belongings"]), 1)

    def test_mind_and_admin_show_where_it_went(self):
        _, r, _ = make()
        give(r, "lamp")
        row = wants.public(r.s)[0]
        self.assertEqual(row["status"], "granted")
        self.assertIn("warehouse", row["where"])


if __name__ == "__main__":
    unittest.main()
