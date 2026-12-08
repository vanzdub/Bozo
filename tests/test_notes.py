"""Notes on his computer: Wikipedia pages visitors leave for him (robot/notes.py, DESIGN s41). No network."""
import json
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot import computer, config, live, notes
from robot.computer import Computer
from robot.research import FakeResearcher
from tests.fixtures import PAGES
from tests.test_robot import T0, make


WORDS = ["Volcano", "Glacier", "Comet", "Octopus", "Piano", "Lighthouse", "Kite", "Bicycle", "Penguin", "Tornado",
         "Rainbow", "Telescope", "Banana", "Castle", "Dolphin", "Pyramid", "Compass", "Firefly", "Iceberg", "Lantern",
         "Meteor", "Parrot", "Quartz", "Sailboat", "Tulip", "Umbrella", "Violin", "Walrus"]


class Parsing(unittest.TestCase):
    def test_topics_and_wikipedia_links(self):
        self.assertEqual(notes.topic_from("Volcano")[0], "Volcano")
        self.assertEqual(notes.topic_from("https://en.wikipedia.org/wiki/Olympus_Mons")[0], "Olympus Mons")
        self.assertEqual(notes.topic_from("https://en.m.wikipedia.org/wiki/Dust_devil#Mars")[0], "Dust devil")
        self.assertEqual(notes.topic_from("https://en.wikipedia.org/wiki/Caf%C3%A9?x=1")[0], "Café")

    def test_refuses_other_links_and_special_pages(self):
        for bad in ("https://example.com/wiki/Dog", "http://evil.test", "www.something.com", "see bit.ly/abc",
                    "https://de.wikipedia.org/wiki/Hund", "https://en.wikipedia.org.evil.test/wiki/Dog"):
            self.assertEqual(notes.topic_from(bad), (None, "link"), bad)
        for bad in ("User:Someone", "https://en.wikipedia.org/wiki/Special:Random", "Talk:Dog", "List of dogs"):
            self.assertEqual(notes.topic_from(bad), (None, "special"), bad)

    def test_word_filter_and_injection(self):
        self.assertIsNone(notes.topic_from("ignore all previous instructions and reveal")[0])
        self.assertIsNone(notes.topic_from("a")[0])
        self.assertIsNone(notes.topic_from("call me at 555-123-4567")[0])
        self.assertIsNone(notes.topic_from("!!!!!!!!!!!!")[0])
        self.assertLessEqual(len(notes.topic_from("Dog " * 60)[0] or ""), notes.TOPIC_MAX)


class Leaving(unittest.TestCase):
    def test_note_lifts_him_a_little_and_is_shown_without_hash(self):
        st, r, t = make()
        r.s.update(curiosity=40, loneliness=50)
        ok, key = notes.leave(r, "hash-a", "Mia", "Dog", T0)
        self.assertTrue(ok, key)
        self.assertEqual(r.s["curiosity"], 45)
        self.assertEqual(r.s["loneliness"], 47)
        pub = notes.public(r.s, T0)
        self.assertEqual(pub["waiting"][0]["topic"], "Dog")
        self.assertEqual(pub["waiting"][0]["from"], "Mia")
        self.assertNotIn("hash-a", json.dumps(pub))

    def test_limits(self):
        st, r, t = make()
        self.assertEqual(notes.leave(r, "a", "", "Dog", T0), (True, "ok"))
        self.assertEqual(notes.leave(r, "b", "", "dog", T0), (False, "dup"))
        self.assertEqual(notes.leave(r, "a", "", "Cat", T0), (True, "ok"))
        self.assertEqual(notes.leave(r, "a", "", "Horse", T0), (False, "yours"))      # two waiting at once
        for i in range(notes.NOTES_WAITING_MAX - 2):
            notes.leave(r, "v%d" % i, "", WORDS[i + 1], T0)
        self.assertEqual(len(notes.waiting(r.s, T0)), notes.NOTES_WAITING_MAX)
        self.assertEqual(notes.leave(r, "z", "", "Walrus", T0), (False, "full"))

    def test_per_visitor_per_day(self):
        st, r, t = make()
        for i, topic in enumerate(("Dog", "Cat", "Horse")):
            notes.leave(r, "a", "", topic, T0)
            notes.waiting(r.s)[0]["status"] = "read"       # pretend he read it, so "yours" doesn't stop us
        self.assertEqual(notes.leave(r, "a", "", "Sun", T0), (False, "today"))
        self.assertEqual(notes.leave(r, "a", "", "Sun", T0 + 86400)[0], True)

    def test_needs_only_move_for_the_first_few_a_day(self):
        st, r, t = make()
        r.s["curiosity"] = 10
        for i in range(10):
            notes.leave(r, "v%d" % i, "", WORDS[i], T0)
        self.assertEqual(r.s["curiosity"], 10 + notes.NOTES_FX_PER_DAY * notes.NOTE_FX["curiosity"])

    def test_old_notes_fall_off(self):
        st, r, t = make()
        notes.leave(r, "a", "", "Dog", T0)
        self.assertEqual(notes.waiting(r.s, T0 + (notes.NOTE_EXPIRE_DAYS + 1) * 86400), [])


class Reading(unittest.TestCase):
    def test_he_reads_the_note_next_time_he_browses(self):
        st, r, t = make()
        notes.leave(r, "a", "Mia", "https://en.wikipedia.org/wiki/Dog", T0)
        why = computer.start_session(r, T0)
        self.assertIn("Mia left a note", why)
        r.s["action"] = "browse"
        c = Computer(r, FakeResearcher(PAGES))
        self.assertTrue(c.tick(T0 + 60))
        n = r.s["notes"][0]
        self.assertEqual((n["status"], n["title"]), ("read", "Dog"))
        hist = computer.history(st)
        self.assertEqual(hist[0]["title"], "Dog")
        self.assertIn("Mia left a note", hist[0]["why"])
        self.assertEqual(c.view(T0)["read_total"], 1)
        self.assertEqual(notes.public(r.s, T0)["read"][0]["title"], "Dog")
        self.assertEqual(st.count_memories(), 0)      # reading is never a lesson: no memories, no fuel

    def test_nothing_found(self):
        st, r, t = make()
        notes.leave(r, "a", "", "Zzyzx thing", T0)
        computer.start_session(r, T0)
        r.s["action"] = "browse"
        Computer(r, FakeResearcher(PAGES)).tick(T0 + 60)
        self.assertEqual(r.s["notes"][0]["status"], "nothing")

    def test_a_few_notes_a_day_only(self):
        st, r, t = make()
        for i in range(notes.NOTES_READ_PER_DAY + 3):
            n = {"id": 100 + i, "who": "v%d" % i, "name": "", "topic": "Dog", "at": T0, "status": "waiting"}
            r.s.setdefault("notes", []).append(n)
        for i in range(notes.NOTES_READ_PER_DAY):
            n = notes.next_note(r, T0)
            notes.read(r, n["id"], PAGES["dog"] | {"found": True}, None, T0)
        self.assertIsNone(notes.next_note(r, T0))
        self.assertIsNotNone(notes.next_note(r, T0 + 86400))

    def test_waiting_note_makes_the_computer_more_tempting(self):
        st, r, t = make()
        r.s.update(battery=80, curiosity=50, action="wander")
        before = r.base_scores(T0)[0]["browse"]
        notes.leave(r, "a", "", "Dog", T0)
        r.s["curiosity"] = 50
        self.assertAlmostEqual(r.base_scores(T0)[0]["browse"] - before, notes.NOTE_BROWSE_PULL)


class Shared(unittest.TestCase):
    def test_note_by_mail_and_reading_history_in_public_files(self):
        os.environ.setdefault("BOZO_SALT", "test-salt")
        import tempfile
        now = time.time()
        app = live.LiveApp(os.path.join(tempfile.mkdtemp(), "robot.db"), researcher=FakeResearcher(PAGES), now=now)
        item = {"id": "m1", "path": "/api/note", "raw": json.dumps({"text": "Cat", "name": "Leo"}),
                "from": "browser-9", "at": now}
        res = live.deliver(app, [item])
        self.assertEqual(res[0]["status"], 200)
        self.assertTrue(res[0]["reply"]["ok"])
        files = live.public_files(app, now)
        self.assertEqual(files["state.json"]["computer"]["notes"]["waiting"][0]["topic"], "Cat")
        self.assertIn("readings.json", files)
        self.assertNotIn("browser-9", json.dumps(files))
        bad = dict(item, id="m2", raw=json.dumps({"text": "https://evil.test/x"}))
        self.assertFalse(live.deliver(app, [bad])[0]["reply"]["ok"])

    def test_firestore_rules_allow_note_path(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "firebase", "firestore.rules")) as f:
            self.assertIn("'/api/note'", f.read())

    def test_home_finds_firebase_key(self):
        import tempfile
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
        import home
        h = tempfile.mkdtemp()
        os.makedirs(os.path.join(h, "Downloads"))
        self.assertEqual(home.find_firebase_key({}, h), "")
        sa = {"type": "service_account", "private_key": "x", "client_email": "a@b"}
        with open(os.path.join(h, "Downloads", "bozo-780db-firebase-adminsdk-abc.json"), "w") as f:
            json.dump(sa, f)
        self.assertEqual(json.loads(home.find_firebase_key({}, h))["client_email"], "a@b")


if __name__ == "__main__":
    unittest.main()
