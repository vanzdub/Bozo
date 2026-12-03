"""His beliefs about his world, with sureness 0..1 (robot/beliefs.py). No network."""
import copy, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot import beliefs, config
from robot.llm import LLM
from tests.test_robot import T0, make

DAY = 86400


def lesson(st, at, status, verdict=""):
    st.add_lesson(received_at=at, text="x", name="", contributor="h", kind="fact", status=status, verdict=verdict, topic="x")


def nights(r, n, start=T0, each=None):
    out = []
    for i in range(n):
        t = start + i * DAY
        if each:
            each(t)
        out += beliefs.review(r, t)
    return out


class Beliefs(unittest.TestCase):
    def test_starts_with_no_idea_and_waits_a_couple_of_days(self):
        st, r, _ = make()
        for b in beliefs.public(r.s):
            self.assertEqual(b["sure"], 0.5)
            self.assertEqual(b["words"], "half believes it")
        self.assertEqual(beliefs.review(r, T0 + DAY), [])
        self.assertEqual(r.s["beliefs"]["kind"]["sure"], 0.5)

    def test_visitors_most_days_make_him_believe_people_are_kind(self):
        st, r, _ = make()
        said = nights(r, 12, T0 + 3 * DAY, each=lambda t: lesson(st, t - 3600, "confirmed", "confirmed"))
        b = r.s["beliefs"]["kind"]
        self.assertGreater(b["sure"], 0.65)
        self.assertIn("visitors came on", b["why"])
        self.assertTrue(any("starting to think people who visit me are kind" in l for l in said))
        self.assertTrue(st.events_of("belief", 0))

    def test_nobody_visiting_makes_him_doubt_it(self):
        st, r, _ = make()
        nights(r, 10, T0 + 3 * DAY)
        b = r.s["beliefs"]["kind"]
        self.assertLess(b["sure"], 0.4)
        self.assertEqual(b["why"], "nobody has visited me for two weeks")

    def test_wrong_lessons_lower_trust_in_what_he_is_taught(self):
        st, r, _ = make()
        for i in range(8):
            lesson(st, T0 + i * 3600, "contradicted", "contradicted")
        lesson(st, T0 + 9 * 3600, "confirmed", "confirmed")
        nights(r, 8, T0 + 3 * DAY)
        b = r.s["beliefs"]["true"]
        self.assertLess(b["sure"], 0.3)
        self.assertIn("1 of the last 9 lessons", b["why"])

    def test_too_little_evidence_leaves_it_alone(self):
        st, r, _ = make()
        lesson(st, T0, "contradicted", "contradicted")
        nights(r, 5, T0 + 3 * DAY)
        self.assertEqual(r.s["beliefs"]["true"]["sure"], 0.5)

    def test_dust_storms_and_a_worn_body(self):
        st, r, _ = make()
        r.s["storm_starts"] = [T0 + 2 * DAY, T0 + 4 * DAY, T0 + 6 * DAY]
        r.s["wear"], r.s["parts"] = 90, 0
        nights(r, 6, T0 + 7 * DAY)
        self.assertLess(r.s["beliefs"]["gentle"]["sure"], 0.45)
        self.assertIn("dust storms came through", r.s["beliefs"]["gentle"]["why"])
        self.assertLess(r.s["beliefs"]["body"]["sure"], 0.35)
        self.assertIn("no spare parts", r.s["beliefs"]["body"]["why"])

    def test_no_flip_flopping_at_the_line(self):
        st, r, _ = make()
        b = r.s["beliefs"]["body"]
        b["sure"], b["said"] = 0.59, "half believes it"
        # evidence that sits right at 0.6: he crosses the line only by a hair, so he says nothing
        r.s["wear"], r.s["parts"] = 41, 0
        said = nights(r, 6, T0 + 3 * DAY)
        self.assertEqual([l for l in said if "old body" in l], [])

    def test_beliefs_never_touch_needs_fuel_or_memories(self):
        st, r, _ = make()
        r.s["stocks"] = {k: 1.5 for k in r.s["stocks"]}
        before = {k: copy.deepcopy(r.s[k]) for k in config.NEEDS + ("stocks", "drain_pending", "wear", "parts")}
        n = st.count_memories()
        nights(r, 10, T0 + 3 * DAY, each=lambda t: lesson(st, t - 60, "confirmed", "confirmed"))
        self.assertEqual(before, {k: r.s[k] for k in before})
        self.assertEqual(n, st.count_memories())
        self.assertNotIn("home", json.dumps(beliefs.BELIEFS).lower())

    def test_history_is_capped(self):
        st, r, _ = make()
        nights(r, config.BELIEF_HISTORY + 10, T0 + 3 * DAY)
        self.assertEqual(len(r.s["beliefs"]["kind"]["hist"]), config.BELIEF_HISTORY)

    def test_old_saves_get_beliefs(self):
        st, r, _ = make()
        del r.s["beliefs"]
        self.assertEqual(len(beliefs.public(r.s)), len(beliefs.BELIEFS))
        beliefs.review(r, T0 + 5 * DAY)
        self.assertEqual(set(r.s["beliefs"]), {k for k, _ in beliefs.BELIEFS})


class BrainPage(unittest.TestCase):
    def test_mind_view_has_the_brain_parts(self):
        from robot.research import FakeResearcher
        from robot.server import App
        from tests.fixtures import PAGES
        app = App(os.path.join(tempfile.mkdtemp(), "m.db"), researcher=FakeResearcher(PAGES),
                  llm=LLM(None, key="", cap=0), now=T0)
        app.llm.store = app.store
        app.teacher.teach("A dog is a mammal", "Ann", "a", T0)
        app.teacher.process_queue(T0, 10)
        app.robot.sort(T0 + 30)
        d = app.mind(T0 + 60)
        self.assertEqual(len(d["beliefs"]), len(beliefs.BELIEFS))
        for b in d["beliefs"]:
            self.assertTrue(0 <= b["sure"] <= 1)
            self.assertIn(b["words"], [w for _, w in beliefs.WORDS])
        self.assertEqual(set(d["needs"]), {"battery", "curiosity", "confusion", "loneliness"})
        self.assertGreaterEqual(d["memory"]["kept"], 1)
        self.assertEqual(d["memory"]["clear"][0]["how"], "clear as day")
        self.assertIn("belief_changes", d)
        dump = json.dumps(d)
        self.assertNotIn("contributor", dump)
        self.assertNotIn("stocks", dump)       # hidden progress never reaches the page


if __name__ == "__main__":
    unittest.main()
