"""His research rack: he draws pages he read on his own computer. No network."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot import computer, config, sketches
from robot.computer import Computer
from robot.research import FakeResearcher
from tests.fixtures import PAGES
from tests.test_computer import at_computer
from tests.test_robot import T0, make


def read_session(r, topic="dog", pages=4, now=T0):
    c = Computer(r, FakeResearcher(PAGES))
    at_computer(r, topic, now)
    for i in range(pages + 1):
        c.tick(now + i * config.BROWSE_PAGE_EVERY_MIN * 60)
    computer.end_session(r, now + 3600)
    return c


def draw_now(r, now):
    r.s.update(action="draw", left=30, streak=0)
    sketches.start(r, now)
    r.s["left"] = 0
    r._finish(now + 1800)


class Rack(unittest.TestCase):
    def setUp(self):              # he always likes a page here (the chance is tested below)
        self._chance, config.SKETCH_CHANCE = config.SKETCH_CHANCE, 1.0

    def tearDown(self):
        config.SKETCH_CHANCE = self._chance

    def test_not_every_session(self):
        config.SKETCH_CHANCE = 0.0
        st, r, t = make()
        read_session(r, "dog")
        self.assertFalse(r.s.get("sketch_next"))

    def test_leaving_the_computer_queues_his_favourite_page(self):
        st, r, t = make()
        read_session(r, "dog")
        q = r.s["sketch_next"]
        self.assertEqual(len(q), 1)
        titles = [p["title"] for p in r.s["browse"]["trail"]]
        self.assertIn(q[0]["title"], titles)

    def test_easel_draws_the_page_and_pins_it_on_his_rack(self):
        st, r, t = make()
        read_session(r, "sun")
        title = r.s["sketch_next"][0]["title"]
        before = (dict(r.s["stocks"]), st.count_memories(), r.active_count())
        draw_now(r, T0 + 7200)
        self.assertEqual(st.count_sketches(), 1)
        self.assertEqual(r.s["sketch_next"], [])
        row = st.sketches()[0]
        self.assertEqual(row["title"], title)
        self.assertTrue(row["drawing"]["objects"])
        self.assertIn("research rack", st.recent_events(1)[0]["text"])
        # no fuel, no lesson racks, no memories: it's just his
        self.assertEqual(before, (r.s["stocks"], st.count_memories(), r.active_count()))
        pub = sketches.rack(st, T0 + 8000)[0]
        self.assertEqual(pub["badge"], sketches.BADGE)
        self.assertTrue(pub["tour"])
        self.assertNotIn("teacher", json.dumps(pub))
        for s in pub["sources"]:
            self.assertTrue(s["url"].startswith("https://en.wikipedia.org/wiki/"))

    def test_a_waiting_page_pulls_him_to_the_easel_and_rules_pick_it(self):
        st, r, t = make()
        r.s.update(battery=70.0, curiosity=50.0, confusion=20.0, loneliness=20.0)
        plain = r.base_scores(T0)[0]["draw"]
        read_session(r, "dog")
        self.assertGreaterEqual(r.base_scores(T0)[0]["draw"] - plain, config.SKETCH_DRAW_PULL)
        for _ in range(400):     # whims: sooner or later he picks the easel
            r.s.update(action="tinker", left=0, streak=0, battery=70.0, curiosity=50.0)
            r.choose(T0)
            if r.s["action"] == "draw":
                break
        self.assertEqual(r.s["action"], "draw")
        self.assertEqual(r.s["sketch"]["title"], r.s["sketch_next"][0]["title"])

    def test_a_lesson_interrupts_and_the_page_waits(self):
        st, r, t = make()
        read_session(r, "dog")
        r.s.update(action="draw", left=30)
        sketches.start(r, T0)
        r.s["sketch"] = None          # what _start_work does when a lesson arrives
        r._finish(T0 + 600)
        self.assertEqual(st.count_sketches(), 0)
        self.assertEqual(len(r.s["sketch_next"]), 1)

    def test_queue_is_capped_and_rack_never_draws_a_page_twice(self):
        st, r, t = make()
        for i, topic in enumerate(["dog", "sun", "mars", "cat", "horse"]):
            read_session(r, topic, now=T0 + i * 86400 * 4)
        self.assertLessEqual(len(r.s["sketch_next"]), config.SKETCH_QUEUE)
        job = dict(r.s["sketch_next"][0])
        draw_now(r, T0 + 86400 * 30)
        r.s["sketch_next"].insert(0, job)
        draw_now(r, T0 + 86400 * 31)
        self.assertEqual(st.count_sketches("reading_id=?", (job["rid"],)), 1)

    def test_same_page_is_not_drawn_twice_on_his_rack(self):
        st, r, t = make()
        read_session(r, "sun", pages=1)
        r.s["sketch_next"] = [{"rid": st.readings("title='Sun'")[0]["id"], "title": "Sun"}]   # he liked the Sun page best
        draw_now(r, T0 + 7200)
        read_session(r, "sun", pages=1, now=T0 + 86400 * 5)     # read the Sun page again days later
        self.assertNotIn("Sun", [x["title"] for x in r.s.get("sketch_next") or []])
        r.s["sketch_next"] = [{"rid": st.readings("title='Sun'")[0]["id"], "title": "Sun"}]
        draw_now(r, T0 + 86400 * 6)
        self.assertEqual(st.count_sketches("title='Sun'"), 1)

    def test_no_session_no_sketch(self):
        st, r, t = make()
        draw_now(r, T0)
        self.assertEqual(st.count_sketches(), 0)

    def test_endpoint_and_state(self):
        from robot.llm import LLM
        from robot.server import App
        app = App(os.path.join(tempfile.mkdtemp(), "s.db"), researcher=FakeResearcher(PAGES),
                  llm=LLM(None, key="", cap=0), now=T0)
        app.llm.store = app.store
        read_session(app.robot, "sun")
        app.robot.s.update(action="draw", left=30)
        sketches.start(app.robot, T0 + 4000)
        self.assertTrue(app.state(T0 + 4000)["sketching"])
        app.robot._finish(T0 + 5000)
        rows = sketches.rack(app.store, T0 + 6000)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["state"], "fresh")


if __name__ == "__main__":
    unittest.main()
