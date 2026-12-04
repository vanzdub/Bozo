"""Looking up the right article and matching words fairly (bee / tree / turtle).

Bee, Bee sting, Tree and Dog are the real summaries Bozo fetched on 2026-12-03 (from
his research cache). Turtle is written after the real article's lead; no network here.
"""
import unittest
import urllib.parse

from robot import factcheck
from robot.classify import classify
from robot.research import WikiResearcher, best_title, FakeResearcher
from robot.textutil import root
from tests.test_robot import make, T0

BEE = {"title": "Bee", "url": "https://en.wikipedia.org/wiki/Bee", "description": "Clade of insects",
       "extract": "Bees are winged insects that form a monophyletic clade Anthophila within the superfamily "
                  "Apoidea of the order Hymenoptera, with over 20,000 known species in seven recognized "
                  "families. Some species – including honey bees, bumblebees, and stingless bees – are "
                  "social insects living in colonies, whereas over 90% of bee species – including mason "
                  "bees, carpenter bees, leafcutter bees, and sweat bees – are solitary.",
       "wikidata": {"id": "Q7307", "isa": ["clade", "insect", "taxonomic rank", "taxon", "arthropod",
                                           "invertebrate"], "aliases": ["anthophila", "apiformes", "bees"]}}
BEE_STING = {"title": "Bee sting", "url": "https://en.wikipedia.org/wiki/Bee_sting",
             "description": "Puncture wound caused by a bee's stinger",
             "extract": "A bee sting is the wound and pain caused by the stinger of a female bee puncturing "
                        "skin. Bee stings differ from insect bites, with the venom of stinging insects having "
                        "considerable chemical variation.",
             "wikidata": {"id": "Q1052929", "isa": ["animal bite", "wound", "injury", "disease"], "aliases": []}}
TREE = {"title": "Tree", "url": "https://en.wikipedia.org/wiki/Tree",
        "description": "Perennial woody plant with elongated trunk",
        "extract": "In botany, a tree is a perennial plant with an elongated stem, or trunk, usually supporting "
                   "branches and leaves. In some usages, the definition of a tree may be narrower, e.g., "
                   "including only woody plants with secondary growth, only plants that are usable for "
                   "timber, or only plants above a specified height. Wider definitions include taller palms, "
                   "tree ferns, bananas, and bamboos.",
        "wikidata": {"id": "Q10884", "isa": ["plant life-form", "woody plant", "plant", "taxon", "organism"],
                     "aliases": ["arbor", "trees"]}}
TURTLE = {"title": "Turtle", "url": "https://en.wikipedia.org/wiki/Turtle", "description": "Order of reptiles",
          "extract": "Turtles are reptiles of the order Testudines, characterized by a special shell developed "
                     "mainly from their ribs. Modern turtles are divided into two major groups, the side-necked "
                     "turtles and hidden neck turtles, which differ in the way the head retracts.",
          "wikidata": {"id": "Q223044", "isa": ["taxon", "order", "taxonomic rank"], "aliases": ["testudines"]}}
DOG = {"title": "Dog", "url": "https://en.wikipedia.org/wiki/Dog", "description": "Domesticated species of canid",
       "extract": "The dog is a domesticated descendant of wolves. Also called the domestic dog, it was "
                  "selectively bred during the Late Pleistocene by hunter-gatherers.",
       "wikidata": {"id": "Q144", "isa": ["domesticated mammal", "pet", "mammal", "vertebrate", "organism"],
                    "aliases": ["domestic dog", "dogs"]}}

BEE_LESSON = ('Bee: "A bee is a flying insect that drinks nectar and collects pollen. Only honeybees make '
              'honey, and they make it from nectar, not pollen. Not all bees are black and yellow."')
TURTLE_LESSON = ('Turtle: "A turtle is a reptile, not a mammal. It has a bony shell, lays eggs and breathes '
                 'air. Many turtles are brown or olive, not green, and some, like snapping turtles, can bite."')
TREE_LESSON = ('Tree: "A tree is a perennial woody plant with a trunk, branches and roots. Some trees live '
               'for thousands of years."')


def found(page):
    return dict(page, found=True, disambiguation=False)


def verdict(text, page):
    return factcheck.check(text, classify(text), found(page))


class TestSubject(unittest.TestCase):
    def test_label_and_quotes_do_not_leak_into_the_subject(self):
        for text, topic in ((BEE_LESSON, "bee"), (TURTLE_LESSON, "turtle"), (TREE_LESSON, "tree")):
            c = classify(text)
            self.assertEqual(c["topic"], topic)
            self.assertEqual(c["claim"]["relation"], "is")

    def test_a_later_verb_does_not_swallow_the_is_sentence(self):
        c = classify("turtles are green mammals that live in and out of water, they are peaceful species")
        self.assertEqual(c["topic"], "turtles")
        self.assertEqual(c["claim"]["relation"], "is")
        c = classify("a bee is a flying insect that drinks nectar")
        self.assertEqual((c["topic"], c["claim"]["relation"]), ("bee", "is"))

    def test_plain_verb_lessons_still_parse(self):
        self.assertEqual(classify("Cats eat mice")["claim"]["relation"], "eats")
        self.assertEqual(classify("dogs have four legs")["claim"]["relation"], "has")
        self.assertEqual(classify("Shakespeare wrote Hamlet")["claim"]["subject"], "Shakespeare")
        self.assertEqual(classify("St. Louis is a city in the USA")["topic"], "St. Louis")

    def test_a_colon_that_is_not_a_label_stays(self):
        c = classify("Ratio: three to one")
        self.assertNotEqual(c["topic"], "three one")

    def test_head_noun_of_the_object(self):
        self.assertEqual(factcheck._head("flying insect that drinks nectar")[1], "insect")
        self.assertEqual(factcheck._head("reptile, not a mammal")[1], "reptile")
        self.assertEqual(factcheck._head("long-lived, perennial plant that usually has a stem")[1], "plant")
        self.assertEqual(factcheck._head("perennial woody plant with a trunk, branches and roots")[1], "plant")
        self.assertEqual(factcheck._head("green mammals that live in water")[1], "mammals")
        self.assertEqual(factcheck._head("city in Germany")[1:], ("city", "germany"))


class TestVerdicts(unittest.TestCase):
    def test_good_lessons_check_out(self):
        for text, page in ((BEE_LESSON, BEE), (TURTLE_LESSON, TURTLE), (TREE_LESSON, TREE)):
            v = verdict(text, page)
            self.assertEqual(v["verdict"], "confirmed", (text, v))

    def test_the_first_wordings_check_out_too(self):
        self.assertEqual(verdict("a bee is a black and yellow insect that flies and collects polene to "
                                 "create honey", BEE)["verdict"], "confirmed")
        self.assertEqual(verdict("A tree is a long-lived, perennial plant that usually has a single woody "
                                 "stem (a trunk) supporting branches", TREE)["verdict"], "confirmed")

    def test_turtles_are_not_mammals(self):
        v = verdict("turtles are green mammals that live in and out of water, they are peaceful species", TURTLE)
        self.assertEqual(v["verdict"], "contradicted")
        self.assertIn("not a mammal", v["note"])

    def test_old_wrong_claims_still_flagged(self):
        self.assertEqual(verdict("A dog is a horse", DOG)["verdict"], "contradicted")
        self.assertEqual(verdict("A dog is a mammal", DOG)["verdict"], "confirmed")
        self.assertEqual(verdict("A bee is a fish", BEE)["verdict"], "contradicted")

    def test_word_forms_match(self):
        for a, b in (("flying", "flies"), ("fly", "flies"), ("drinks", "drinking"), ("collects", "collect"),
                     ("making", "makes"), ("insects", "insect"), ("trees", "tree"), ("bees", "bee")):
            self.assertEqual(root(a), root(b), (a, b))
        page = found(dict(BEE, extract="Bees are insects. They fly from flower to flower, drinking nectar "
                                       "and collecting pollen."))
        x = factcheck.explain("A bee is a flying insect that drinks nectar and collects pollen",
                              classify("A bee is a flying insect that drinks nectar and collects pollen"), page)
        self.assertEqual(x["off"], [])
        self.assertIn("flying", x["right"])


class FakeWeb(WikiResearcher):
    """WikiResearcher with canned HTTP answers (no network)."""

    def __init__(self, summaries, hits):
        super().__init__()
        self.summaries, self.hits, self.urls = summaries, hits, []

    def _get(self, url, params=None):
        self.urls.append((url, params))
        if params and params.get("list") == "search":
            return {"query": {"search": [{"title": t} for t in self.hits]}}
        if params and params.get("action") == "wbgetentities":
            return {"entities": {}}
        title = urllib.parse.unquote(url.rsplit("/", 1)[-1]).replace("_", " ")
        s = self.summaries.get(title)
        return dict(s, content_urls={"desktop": {"page": "https://en.wikipedia.org/wiki/" + title}}) if s else None


class TestLookup(unittest.TestCase):
    def test_exact_title_first(self):
        web = FakeWeb({"Bee": {"title": "Bee", "description": "Clade of insects", "extract": "Bees..."}},
                      ["Bee sting", "Bee"])
        res = web.lookup("bee")
        self.assertEqual(res["title"], "Bee")
        self.assertFalse(any(p and p.get("list") == "search" for _, p in web.urls))

    def test_search_prefers_the_hit_named_like_the_topic(self):
        web = FakeWeb({"Turtle": {"title": "Turtle", "extract": "Turtles are reptiles."},
                       "Bathers with a Turtle": {"title": "Bathers with a Turtle", "extract": "A painting."}},
                      ["Bathers with a Turtle", "Turtle"])
        web.summaries["Turtles"] = None
        self.assertEqual(web.lookup("turtles")["title"], "Turtle")

    def test_disambiguation_falls_back_to_search(self):
        web = FakeWeb({"Mercury": {"title": "Mercury", "type": "disambiguation", "extract": "may refer to"},
                       "Mercury (planet)": {"title": "Mercury (planet)", "extract": "Mercury is a planet."}},
                      ["Mercury (planet)", "Mercury (element)"])
        self.assertEqual(web.lookup("mercury")["title"], "Mercury (planet)")

    def test_best_title(self):
        self.assertEqual(best_title("bee", ["Bee sting", "Bee"]), "Bee")
        self.assertEqual(best_title("turtles", ["Bathers with a Turtle", "Turtle"]), "Turtle")
        self.assertEqual(best_title("dog", ["Dog (film)", "Dogs in war"]), "Dog (film)")
        self.assertEqual(best_title("xyz", ["Something"]), "Something")


class TestRecheck(unittest.TestCase):
    def test_teaching_an_unsure_lesson_again_looks_it_up_again(self):
        st, r, t = make({"bee": BEE, "bee bee": BEE_STING})
        t.teach(BEE_LESSON, "Mark", "m", T0)
        t.process_queue(T0, 10)
        m = st.memories("kind='fact'")[0]
        # how it was stored before this fix: looked up as "bee bee", unsure
        st.update_memory(m["id"], topic="bee bee", verdict="unclear", confidence=0.3)
        res = t.teach(BEE_LESSON, "Mark", "m", T0 + 3600)
        self.assertEqual(res["status"], "checking")
        t.process_queue(T0 + 3600, 10)
        m2 = st.memory(m["id"])
        self.assertEqual((m2["topic"], m2["verdict"]), ("bee", "confirmed"))
        self.assertEqual(st.lesson(res["lesson_id"])["status"], "confirmed")
        self.assertEqual(len(st.memories("kind='fact'")), 1)
        # and once it is sorted, teaching it again is just a repeat
        again = t.teach(BEE_LESSON, "Mark", "m", T0 + 7200)
        self.assertEqual(again["status"], "duplicate")


if __name__ == "__main__":
    unittest.main()
