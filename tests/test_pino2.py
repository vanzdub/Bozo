"""Pip, promises, familiar faces, what's on, weekly letter, character sheet. No network."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot import character, config, faces, letter, pet, promises, salvage, whatson
from robot.chat import Chat
from robot.engine import day_key
from tests.test_robot import T0, make


class Pip(unittest.TestCase):
    def test_pip_lives_and_logs_without_fuel(self):
        _, r, _ = make()
        stocks = dict(r.s["stocks"])
        for i in range(600):
            pet.step(r, T0 + i * 60, 1, False, True, 0)
        p = r.s["pet"]
        for k in ("charge", "dust", "zoom"):
            self.assertTrue(0 <= p[k] <= 100)
        self.assertIn("PIP LOG", pet.nightly(r, T0 + 36000, 3))
        self.assertEqual(r.s["stocks"], stocks)

    def test_old_robot_gets_pip(self):
        st, r, _ = make()
        del r.s["pet"]; r.save()
        from robot.engine import Robot
        r2 = Robot(st, now=T0 + 60)
        self.assertEqual(r2.s["pet"]["name"], config.PET_NAME)


class Promises(unittest.TestCase):
    def test_promise_is_kept_and_told_only_to_that_visitor(self):
        _, r, t = make()
        c = Chat(t)
        res, _ = c.prepare("can you look up volcanoes?", "Ann", "hashA", now=T0)
        self.assertTrue(res.get("promised"))
        p = promises.next_topic(r.s)
        promises.keep(r, p["id"], {"title": "Volcano", "extract": "A volcano is a rupture. More.", "url": ""}, T0 + 60)
        self.assertEqual(promises.told(r, "hashB", T0 + 120), [])     # same name, other hash: nothing
        told = promises.told(r, "hashA", T0 + 120)
        self.assertEqual(len(told), 1)
        self.assertIn("volcano is a rupture", promises.report_line(told[0]))

    def test_limits_and_drop(self):
        _, r, _ = make()
        for i in range(5):
            promises.make(r, "h", "", "topic%d" % i, T0)
        self.assertEqual(sum(p["status"] == "open" for p in r.s["promises"]), config.PROMISES_PER_VISITOR)
        promises.review(r, T0 + (config.PROMISE_DROP_DAYS + 1) * 86400)
        self.assertTrue(all(p["status"] == "dropped" for p in r.s["promises"]))


class Faces(unittest.TestCase):
    def test_levels_and_unlocks(self):
        st, r, _ = make()
        self.assertFalse(salvage.leave(st, "kite", "door", "h", "", T0, day_key(T0), "new")[0])
        for d in range(config.FAMILIAR_DAYS):
            faces.note(r, "h", T0 + d * 86400)
        self.assertEqual(faces.level(st, "h"), "familiar")
        self.assertTrue(salvage.leave(st, "kite", "door", "h", "", T0, day_key(T0), "familiar")[0])
        self.assertFalse(salvage.leave(st, "bolt", "dock", "h", "", T0, day_key(T0), "familiar")[0])
        self.assertEqual(faces.about(r, "other", T0)["days"], 0)


class WhatsOn(unittest.TestCase):
    def test_calendar_is_fixed_and_never_repeats(self):
        days = [day_key(T0 + i * 86400) for i in range(200)]
        keys = [whatson.for_day(d) for d in days]
        self.assertEqual(keys, [whatson.for_day(d) for d in days])
        self.assertTrue(10 < sum(1 for k in keys if k) < 150)
        for a, b in zip(keys, keys[1:]):
            if a and b:
                self.assertNotEqual(a, b)


class LetterAndCharacter(unittest.TestCase):
    def test_letter_every_seven_nights(self):
        st, r, _ = make()
        out = [letter.maybe_write(r, T0 + i * 86400, i + 1) for i in range(14)]
        self.assertEqual(sum(1 for x in out if x), 2)
        self.assertTrue(out[6].startswith("Dear Earth"))
        self.assertEqual(len(letter.public(st)), 2)

    def test_character_line_added_then_crossed_out(self):
        _, r, _ = make()
        r.s["born_at"] = T0 - 30 * 86400
        for d in range(14):
            character.observe(r.s, T0 - d * 86400, "wander", 300)
            character.observe(r.s, T0 - d * 86400, "recharge", 300)
        added, _ = character.review(r, T0)
        self.assertIn("explorer", added)
        r.s["char_days"] = {}
        _, dropped = character.review(r, T0 + (config.CHARACTER_FORGET_NIGHTS + 2) * 86400)
        self.assertIn("loves rolling out into the dunes", dropped)


if __name__ == "__main__":
    unittest.main()
