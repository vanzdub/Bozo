"""Search, memory map and question board for the website (robot/explore.py). No network."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot import explore
from tests.test_robot import T0, make, teach


class Explore(unittest.TestCase):
    def setUp(self):
        self.st, self.r, self.t = make()
        teach(self.t, "A dog is a mammal", "a", T0)
        teach(self.t, "A cat is a mammal", "b", T0 + 120)
        teach(self.t, "The sun is a star", "c", T0 + 240)

    def test_search_finds_memories_and_ignores_junk(self):
        d = explore.search(self.st, "mammal", T0 + 300)
        texts = [r["text"] for r in d["results"]]
        self.assertTrue(any("dog" in x.lower() for x in texts))
        self.assertTrue(any("cat" in x.lower() for x in texts))
        self.assertFalse(any("sun" in x.lower() for x in texts))
        self.assertEqual(explore.search(self.st, "", T0)["results"], [])
        self.assertEqual(explore.search(self.st, "the of a", T0)["results"], [])
        # SQL wildcards and quotes are just text
        explore.search(self.st, "%' OR 1=1 --", T0)
        self.assertLessEqual(len(explore.search(self.st, "x" * 500, T0)["q"]), explore.MAX_Q)

    def test_search_does_not_change_him(self):
        before = dict(self.r.s)
        explore.search(self.st, "dog", T0 + 300)
        explore.memory_map(self.st, T0 + 300)
        explore.board(self.r, self.st, T0 + 300)
        self.assertEqual(before, self.r.s)

    def test_map_links_memories_that_share_an_idea(self):
        m = explore.memory_map(self.st, T0 + 300)
        ids = {n["topic"]: n["id"] for n in m["nodes"]}
        self.assertIn("dog", ids)
        pairs = {frozenset((e["a"], e["b"])) for e in m["edges"]}
        self.assertIn(frozenset((ids["dog"], ids["cat"])), pairs)

    def test_board(self):
        self.r.maybe_ask(T0 + 400, force=True)
        b = explore.board(self.r, self.st, T0 + 400)
        self.assertTrue(b["now"] and b["now"]["text"].endswith("?"))
        self.assertIsInstance(b["wondering"], list)


if __name__ == "__main__":
    unittest.main()
