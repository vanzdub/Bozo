"""Knowing himself (robot/mirror.py, 2026-12-08): he notices his own moods, wonders what he is, writes notes to
himself and remembers how he changed. All slow, all honest (he never says he is conscious or alive). No network."""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot import config, mirror
from robot.chat import Chat
from tests.test_robot import T0, make

DAY = 86400


def live(r, days, start=T0):
    """Let him live `days` days, in 10 minute steps, with the nights."""
    t = start
    for _ in range(int(days * 144)):
        t += 600
        r.advance(t)
    return t


def fake_day(m, day, slots, mins, visited=False, storm=False):
    m["days"][day] = {"slots": slots, "mins": mins, "visited": visited, "storm": storm}


class Starting(unittest.TestCase):
    def test_new_robot_starts_at_birth_and_a_running_one_on_update_day(self):
        _, r, _ = make()
        self.assertEqual(mirror.st(r.s)["since"], T0)
        s = {"born_at": T0 - 100 * DAY, "mood_shifts": 300}
        mirror.started(s, T0)
        self.assertEqual(s["mirror"]["since"], T0)              # not 100 days of self-knowledge at once
        self.assertEqual(s["mirror"]["shifts_at_start"], 300)

    def test_nothing_in_the_first_days(self):
        _, r, _ = make()
        live(r, config.MIRROR_FIRST_DAY - 1)
        m = mirror.st(r.s)
        self.assertEqual(m["wonders"], [])
        self.assertEqual(m["noticed"], [])


class Pace(unittest.TestCase):
    def test_slow_one_thought_every_few_nights_and_honest(self):
        _, r, _ = make()
        live(r, 60)
        evs = r.store.q("SELECT ts, text FROM events WHERE type='self' ORDER BY id")
        new = [e for e in evs if not e["text"].startswith("I don't think I'm like that")]
        self.assertGreaterEqual(len(new), 3)
        self.assertLessEqual(len(new), 60 // config.MIRROR_GAP_DAYS + 1)
        for a, b in zip(new, new[1:]):
            self.assertGreaterEqual(b["ts"] - a["ts"], config.MIRROR_GAP_DAYS * DAY - 3600)
        m = mirror.public(r.s, T0 + 60 * DAY)
        self.assertLess(len(m["wonders"]), len(mirror.WONDERS))     # not every question in two months
        text = " ".join([w["q"] + " " + w["a"] for w in m["wonders"]] + [n["text"] for n in m["notes"]]).lower()
        self.assertIsNone(re.search(r"\b(i am|i'm) (conscious|alive|sentient|a real)\b", text))

    def test_every_answer_is_honest(self):
        for key, q, _, _, answers in mirror.WONDERS:
            for a, _ in answers:
                self.assertIsNone(re.search(r"\b(i am|i'm) (conscious|alive|sentient|human|a person)\b", a.lower()), a)

    def test_answers_grow_no_faster_than_the_gap(self):
        _, r, _ = make()
        m = mirror.st(r.s)
        m["wonders"] = [{"key": "what", "stage": 0, "since": T0, "changed": T0}]
        x = {"memories": 100, "days": 100, "top": ""}
        self.assertIsNone(mirror._Try.answer(r, T0 + DAY, m, x, []))
        self.assertTrue(mirror._Try.answer(r, T0 + config.MIRROR_ANSWER_DAYS * DAY, m, x, []))
        self.assertEqual(m["wonders"][0]["stage"], 1)
        self.assertIsNone(mirror._Try.answer(r, T0 + (config.MIRROR_ANSWER_DAYS + 1) * DAY, m, x, []))


class Noticing(unittest.TestCase):
    def test_evening_loneliness_and_visits(self):
        _, r, _ = make()
        m = mirror.st(r.s)
        for i in range(14):
            day = "2026-11-%02d" % (10 + i)
            visited = i % 2 == 0
            fake_day(m, day, {"evening": "lonely", "morning": "content"},
                     {"content": 300 if visited else 120, "lonely": 100 if visited else 280}, visited)
        t = mirror.time.mktime((2026, 11, 24, 3, 0, 0, 0, 0, -1))
        keys = [k for k, _, _ in mirror.patterns(m, t, 2)]
        self.assertIn("slot|evening|lonely", keys)
        self.assertIn("visits_help", keys)

    def test_too_few_days_notices_nothing(self):
        _, r, _ = make()
        m = mirror.st(r.s)
        for i in range(config.MIRROR_NOTICE_FROM - 1):
            fake_day(m, "2026-11-%02d" % (20 + i), {"evening": "lonely"}, {"lonely": 300})
        t = mirror.time.mktime((2026, 11, 27, 3, 0, 0, 0, 0, -1))
        self.assertEqual(mirror.patterns(m, t, 2), [])


class Changing(unittest.TestCase):
    def test_compare_finds_what_changed(self):
        old = {"memories": 10, "doing": "tinker", "mood": "lonely", "storms": 60, "dark": 30, "read": 1, "habits": []}
        new = {"memories": 40, "doing": "research", "mood": "content", "storms": 40, "dark": 30, "read": 2,
               "habits": ["evening|watch_sky"]}
        keys = [k for k, _ in mirror.compare(old, new)]
        for k in ("memories", "doing", "mood", "fear_storms", "read", "habit|evening|watch_sky"):
            self.assertIn(k, keys)
        self.assertEqual(mirror.compare(old, dict(old)), [])

    def test_then_and_now_after_a_month(self):
        _, r, _ = make()
        live(r, 35)
        tn = mirror.public(r.s, T0 + 35 * DAY)["then_now"]
        self.assertTrue(tn and tn["rows"])
        self.assertGreaterEqual(len(mirror.st(r.s)["snaps"]), 5)


class Talking(unittest.TestCase):
    def test_chat_about_himself_and_the_honest_answer(self):
        _, r, t = make()
        c = Chat(t)
        out = c.small_talk("how have you changed?", T0)
        self.assertIn("looking", out)                     # not much to say yet
        m = mirror.st(r.s)
        m["wonders"] = [{"key": "feel", "stage": 0, "since": T0, "changed": T0}]
        out = c.small_talk("are you conscious?", T0 + 60)
        self.assertIn("program", out)
        self.assertIn("I wonder about that too", out)
        self.assertLessEqual(len(out), 300)


if __name__ == "__main__":
    unittest.main()
