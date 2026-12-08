"""His brain engine (robot/brain.py, 2026-12-08): what's on his mind, a web of linked memories, trains of thought
and slowly learning what helps him. Plain rules, slow on purpose, never makes him know more. No network."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot import brain, config, planner
from tests.test_robot import T0, make

DAY = 86400


def mem(st, topic, text, t=T0, racked=True):
    return st.add_memory({
        "kind": "fact", "verdict": "confirmed", "text": text, "topic": topic, "normalized": text.lower(),
        "fingerprint": topic, "confidence": 1, "base_strength": 1.0, "half_life_days": 180, "hl_mult": 1,
        "created_at": t, "last_recalled_at": t, "racked_at": t if racked else None, "teacher_name": "",
        "teacher_hash": "", "sources": [], "facts": [], "note": "", "links": [], "teachers": [], "fuel": 0})


class Mind(unittest.TestCase):
    def test_things_fade_from_his_mind_and_the_newest_lesson_is_in_front(self):
        st, r, _ = make()
        brain.think_of(r.s, T0, "a", "the moon", "memory", mid=1)
        brain.lesson_arrived(r, 2, "dogs", T0 + 60)
        self.assertEqual(brain.focus(r.s)["what"], "dogs")
        brain._fade_mind(brain.st(r.s), T0 + 2 * DAY)
        self.assertEqual(brain.st(r.s)["mind"], [])

    def test_mind_holds_only_a_few_things(self):
        st, r, _ = make()
        for i in range(12):
            brain.think_of(r.s, T0, "k%d" % i, "thing %d" % i, "memory", mid=i + 1)
        self.assertLessEqual(len(brain.st(r.s)["mind"]), config.BRAIN_MIND_MAX)


class Web(unittest.TestCase):
    def test_alike_memories_get_linked_with_a_reason(self):
        st, r, _ = make()
        a = mem(st, "dog", "a dog is a mammal that barks", T0)
        b = mem(st, "whale", "a whale is a mammal that swims", T0 + 10)
        mem(st, "volcano", "a volcano spits lava", T0 + 20)
        brain.link_new(r, T0 + 30)
        nb = brain.neighbours(r.s, a)
        self.assertIn(b, [x[0] for x in nb])
        self.assertIn("mammal", [x[2] for x in nb if x[0] == b][0])

    def test_not_a_mammal_is_not_about_mammals(self):
        st, r, _ = make()
        a = mem(st, "dog", "a dog is a mammal that barks", T0)
        b = mem(st, "turtle", "a turtle is a reptile, not a mammal", T0 + 10)
        brain.link_new(r, T0 + 30)
        self.assertNotIn("mammal", " ".join(x[2] for x in brain.neighbours(r.s, a) if x[0] == b))

    def test_old_links_from_a_denied_word_are_dropped_once(self):
        st, r, _ = make()
        a = mem(st, "dog", "a dog is a mammal that barks", T0)
        b = mem(st, "turtle", "a turtle is a reptile, not a mammal", T0 + 10)
        c = mem(st, "cat", "a cat is a mammal", T0 + 20)
        brain.strengthen(r.s, a, b, T0, "they both have \u201cmammal\u201d in them", 0.3)
        brain.strengthen(r.s, a, c, T0, "they both have \u201cmammal\u201d in them", 0.3)
        r.s["brain"]["v"] = 1
        brain.recheck(r)
        self.assertNotIn(brain._key(a, b), r.s["brain"]["links"])
        self.assertIn(brain._key(a, c), r.s["brain"]["links"])

    def test_unused_links_fade_away_slowly(self):
        st, r, _ = make()
        brain.strengthen(r.s, 1, 2, T0, "x", config.BRAIN_LINK_START)
        for n in range(30):
            brain.nightly(r, T0 + n * DAY)
        self.assertIn("1-2", brain.st(r.s)["links"])          # a month: still there
        for n in range(30, 400):
            brain.nightly(r, T0 + n * DAY)
        self.assertNotIn("1-2", brain.st(r.s)["links"])       # a year unused: gone

    def test_an_older_bozo_links_what_he_knew_a_few_at_a_time(self):
        st, r, _ = make()
        for i in range(20):
            mem(st, "cat %d" % i, "a cat number %d likes fish" % i, T0 - 30 * DAY)
        brain.link_new(r, T0)
        first = len(brain.st(r.s)["links"])
        self.assertGreater(first, 0)
        self.assertLessEqual(brain.st(r.s)["linked_at"], T0 - 30 * DAY)
        for k in range(5):
            brain.link_new(r, T0 + k)
        self.assertGreater(len(brain.st(r.s)["links"]), first)


class Pondering(unittest.TestCase):
    def test_one_memory_reminds_him_of_another_and_the_link_gets_stronger(self):
        st, r, _ = make()
        a = mem(st, "dog", "a dog is a mammal", T0)
        b = mem(st, "whale", "a whale is a mammal", T0)
        brain.link_new(r, T0)
        w0 = brain.st(r.s)["links"][brain._key(a, b)][0]
        brain.think_of(r.s, T0, "mem:%d" % a, "dog", "memory", mid=a)
        line = brain.begin_ponder(r, T0)
        self.assertTrue(line and "whale" in line)
        got = brain.finish_ponder(r, T0 + 1200)
        self.assertEqual(got["id"], b)
        self.assertGreater(brain.st(r.s)["links"][brain._key(a, b)][0], w0)
        self.assertEqual(brain.focus(r.s)["mid"], b)                 # now the whale is on his mind
        self.assertEqual(st.events_of("thought", T0 - 1, 5)[0]["text"], "dog reminded me of whale.")

    def test_no_links_means_no_train_of_thought(self):
        st, r, _ = make()
        self.assertIsNone(brain.begin_ponder(r, T0))
        self.assertIsNone(brain.finish_ponder(r, T0))


class Learning(unittest.TestCase):
    def _try(self, r, action, t, before, after):
        r.s.update({k: before for k in brain.FEELINGS})
        brain.action_started(r, action, t)
        r.s.update({k: after for k in brain.FEELINGS})
        brain.action_finished(r, action, t + 3600)

    def test_learning_is_slow_and_he_says_what_helps_after_enough_tries(self):
        st, r, _ = make()
        t = T0
        for i in range(40):
            self._try(r, "watch_sky", t, 70, 55)        # helps a lot
            self._try(r, "wander", t, 70, 72)
            self._try(r, "tinker", t, 70, 71)
            t += 3 * 3600
            if i == 2:
                self.assertIsNone(brain.nightly(r, T0 + 8 * DAY))   # a few tries: not sure of anything yet
        r.s["brain"]["last_insight"] = 0
        line = brain.nightly(r, T0 + 8 * DAY)
        self.assertIn("watching the sky for Earth helps", line)
        self.assertIsNone(brain.nightly(r, T0 + 9 * DAY))          # one new thing every few days, not every night

    def test_lean_is_small_only_when_a_feeling_is_strong_and_only_after_a_week(self):
        st, r, _ = make()
        for _ in range(60):
            for a, after in (("watch_sky", 50), ("wander", 72), ("tinker", 71)):
                self._try(r, a, T0, 70, after)
        r.s["loneliness"] = 95
        sc = {"watch_sky": 0.5, "wander": 0.5, "tinker": 0.5}
        self.assertIsNone(brain.pull(r, dict(sc), T0 + 2 * DAY))      # first week: nothing
        got = brain.pull(r, sc, T0 + 8 * DAY)
        self.assertEqual(got, ("watch_sky", "loneliness"))
        self.assertLessEqual(sc["watch_sky"] - 0.5, config.BRAIN_PULL + 1e-9)
        self.assertIn("lonely", planner.rule_why(r, "watch_sky", T0, {"learned": got}))
        r.s.update({k: 20 for k in brain.FEELINGS})
        calm = {"watch_sky": 0.5, "wander": 0.5, "tinker": 0.5}
        self.assertIsNone(brain.pull(r, calm, T0 + 8 * DAY))
        self.assertEqual(calm["watch_sky"], 0.5)

    def test_a_visit_during_an_action_teaches_him_nothing_about_it(self):
        st, r, _ = make()
        r.s["loneliness"] = 80
        brain.action_started(r, "tinker", T0)
        r.s["loneliness"] = 20
        r.s["last_visit_at"] = T0 + 60
        brain.action_finished(r, "tinker", T0 + 3600)
        self.assertEqual(brain.st(r.s)["learn"], {})


class Living(unittest.TestCase):
    def test_a_month_of_life_with_lessons_runs_and_the_page_data_is_plain(self):
        st, r, _ = make()
        for i, (tp, tx) in enumerate([("dog", "a dog is a mammal"), ("cat", "a cat is a mammal"),
                                      ("moon", "the moon is in the sky"), ("sun", "the sun is a star in the sky")]):
            mem(st, tp, tx, T0 + i)
        t = T0
        for _ in range(30 * 144):
            t += 600
            r.advance(t)
        p = brain.public(r, t)
        self.assertGreater(p["links"], 0)
        self.assertTrue(p["learning"])
        for e in p["web"]["edges"]:
            self.assertLessEqual(e["w"], 1.0)
        self.assertNotIn("from_id", str(p["chain"]))


if __name__ == "__main__":
    unittest.main()
