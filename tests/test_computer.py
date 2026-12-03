"""His own computer: choosing to browse, reading Wikipedia pages, clicking links. No network."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot import computer, config, planner
from robot.computer import Computer
from robot.research import FakeResearcher, good_links
from tests.fixtures import PAGES
from tests.test_robot import T0, make, teach


def at_computer(r, topic="dog", now=T0):
    r.s.update(action="browse", left=30, streak=0)
    r.s["browse"] = {"session": 1, "query": topic, "why": "test", "trail": [], "next_at": now, "pages": 0,
                     "done": False, "note": "", "at": now}


class Browsing(unittest.TestCase):
    def test_reads_a_page_then_clicks_a_lead_link(self):
        st, r, t = make()
        c = Computer(r, FakeResearcher(PAGES))
        at_computer(r, "dog")
        rid = c.tick(T0)
        self.assertTrue(rid)
        b = r.s["browse"]
        self.assertEqual(b["trail"][0]["title"], "Dog")
        # list pages, categories and bare years are never followed
        self.assertNotIn("List of dog breeds", b["trail"][0]["links"])
        self.assertNotIn("Category:Dogs", b["trail"][0]["links"])
        self.assertNotIn("1758", b["trail"][0]["links"])
        self.assertIsNone(c.tick(T0 + 60))            # not yet: one page every few minutes
        for i in range(1, 5):
            c.tick(T0 + i * config.BROWSE_PAGE_EVERY_MIN * 60)
        self.assertGreaterEqual(len(b["trail"]), 2)
        self.assertIn(b["trail"][1]["title"], ("Cat", "Horse"))   # Gray wolf has no page in the fixtures
        rows = st.readings()
        self.assertEqual(rows[0]["came_from"], "Dog")
        self.assertTrue(rows[0]["drawing"])

    def test_no_fuel_no_racks_no_memories(self):
        st, r, t = make()
        c = Computer(r, FakeResearcher(PAGES))
        before = (dict(r.s["stocks"]), st.count_memories(), r.active_count())
        at_computer(r, "mars")
        for i in range(5):
            c.tick(T0 + i * config.BROWSE_PAGE_EVERY_MIN * 60)
        self.assertGreaterEqual(st.count_readings(), 2)
        self.assertEqual(before, (r.s["stocks"], st.count_memories(), r.active_count()))

    def test_reading_about_a_lesson_refreshes_that_memory(self):
        st, r, t = make()
        teach(t, "A dog is a mammal", "Ann")
        r.sort(T0)
        m = st.memories("topic='dog'")[0]
        c = Computer(r, FakeResearcher(PAGES))
        at_computer(r, "dog", T0 + 86400 * 20)
        c.tick(T0 + 86400 * 20)
        m2 = st.memory(m["id"])
        self.assertEqual(m2["last_recalled_at"], T0 + 86400 * 20)
        self.assertTrue(st.readings()[0]["reminded"])

    def test_nothing_found_ends_the_session(self):
        st, r, t = make()
        c = Computer(r, FakeResearcher(PAGES))
        at_computer(r, "zzqx")
        self.assertIsNone(c.tick(T0))
        self.assertTrue(r.s["browse"]["done"])
        self.assertIn("found nothing", st.recent_events(1)[0]["text"])

    def test_offline_and_caps(self):
        st, r, t = make()
        c = Computer(r, FakeResearcher(PAGES, fail=True))
        at_computer(r, "dog")
        self.assertIsNone(c.tick(T0))
        self.assertEqual(r.s["browse"]["note"], "no signal")
        self.assertFalse(r.s["browse"]["done"])
        c2 = Computer(r, FakeResearcher(PAGES))
        from robot.engine import day_key
        st.counter_add("browse_pages", day_key(T0), config.BROWSE_PAGES_PER_DAY)
        r.s["browse"]["next_at"] = T0
        self.assertIsNone(c2.tick(T0))
        self.assertTrue(r.s["browse"]["done"])

    def test_not_while_catching_up_or_doing_something_else(self):
        st, r, t = make()
        c = Computer(r, FakeResearcher(PAGES))
        at_computer(r, "dog")
        r.catching_up = True
        self.assertIsNone(c.tick(T0))
        r.catching_up = False
        r.s["action"] = "wander"
        self.assertIsNone(c.tick(T0))

    def test_session_cap(self):
        pages = {"thing%d" % i: {"title": "Thing%d" % i, "extract": "Thing%d is a rock." % i,
                                 "links": ["Thing%d" % (i + 1)]} for i in range(30)}
        st, r, t = make()
        c = Computer(r, FakeResearcher(pages))
        at_computer(r, "thing0")
        for i in range(20):
            c.tick(T0 + i * 3600)
        self.assertEqual(len(r.s["browse"]["trail"]), config.BROWSE_PAGES_PER_SESSION)


class Choosing(unittest.TestCase):
    def test_start_session_prefers_his_question_and_wants(self):
        st, r, t = make()
        r.s["question"] = {"topic": "volcano", "text": "what is a volcano?", "at": T0}
        picks = set()
        for _ in range(40):
            computer.start_session(r, T0)
            picks.add(r.s["browse"]["query"])
        self.assertIn("volcano", picks)
        self.assertIn("find out about volcano", r.s["browse"]["why"] if r.s["browse"]["query"] == "volcano" else
                      "find out about volcano")

    def test_rules_can_choose_it_and_leaving_ends_the_session(self):
        st, r, t = make()
        r.s.update(battery=70.0, curiosity=95.0, confusion=5.0, loneliness=10.0, action="tinker", streak=3, left=0)
        scores, _ = r.base_scores(T0)
        self.assertGreater(scores["browse"], -1)
        self.assertIn("browse", planner.PLACES)
        r.s.update(battery=10.0)
        self.assertLess(r.base_scores(T0)[0]["browse"], -1)     # too drained to sit at the computer
        # leaving the computer logs the trail
        r.s.update(battery=70.0)
        at_computer(r, "dog")
        c = Computer(r, FakeResearcher(PAGES))
        for i in range(5):
            c.tick(T0 + i * 300)
        self.assertGreaterEqual(len(r.s["browse"]["trail"]), 2)
        r.s["left"] = 0
        r.choose(T0 + 1600)
        if r.s["action"] != "browse":
            self.assertTrue(r.s["browse"]["ended"])
            self.assertTrue(any("browsed Wikipedia: Dog" in e["text"] for e in st.recent_events(5)))

    def test_good_links(self):
        self.assertEqual(good_links(["Template:X", "List of things", "2001", "Cat", "Dog", "cat"], "a dog"),
                         ["Dog", "Cat"])


class Views(unittest.TestCase):
    def test_state_and_mind_show_his_computer(self):
        from robot.llm import LLM
        from robot.server import App
        app = App(os.path.join(tempfile.mkdtemp(), "c.db"), researcher=FakeResearcher(PAGES),
                  llm=LLM(None, key="", cap=0), now=T0)
        app.llm.store = app.store
        at_computer(app.robot, "sun")
        app.computer.tick(T0)
        st = app.state(T0 + 10)
        self.assertTrue(st["computer"]["on"])
        self.assertEqual(st["computer"]["page"]["title"], "Sun")
        self.assertTrue(st["computer"]["page"]["url"].startswith("https://en.wikipedia.org/wiki/"))
        d = app.mind(T0 + 10)
        self.assertEqual(d["reading"][0]["badge"], computer.BADGE)
        self.assertNotIn("contributor", json.dumps(d))


if __name__ == "__main__":
    unittest.main()
