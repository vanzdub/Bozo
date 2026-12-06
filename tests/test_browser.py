"""The website version: the same brain behind the browser bridge (robot/browser.py)."""
import collections
import json
import os
import random
import re
import sqlite3
import tempfile
import unittest

from robot import browser, config
from robot.research import FakeResearcher
from tests.fixtures import PAGES

T0 = 1796220000.0
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def make(now=T0, **kw):
    os.environ.setdefault("BOZO_SALT", "test-salt")
    path = os.path.join(tempfile.mkdtemp(), "robot.db")
    return browser.BrowserApp(path, researcher=FakeResearcher(PAGES), now=now, **kw)


def get(app, path, **h):
    r = browser.handle(app, "GET", path, h)
    return r["status"], (json.loads(r["body"]) if r["type"] == "application/json" else r["body"]), r


def post(app, path, body, **h):
    r = browser.handle(app, "POST", path, h, json.dumps(body))
    return r["status"], json.loads(r["body"]), r


class Bridge(unittest.TestCase):
    def test_public_api_answers_like_the_mac(self):
        app = make()
        app.tick(T0 + 60)
        code, st, _ = get(app, "/api/state")
        self.assertEqual(code, 200)
        self.assertEqual(set(st["needs"]), set(config.NEEDS))
        self.assertEqual(st["brain"], "rules")
        for path in ("/api/mind", "/api/wall", "/api/racks", "/api/table", "/api/hello", "/api/diary",
                     "/api/whatson", "/api/map", "/api/questions", "/api/search?q=cat", "/api/chat/hello"):
            self.assertEqual(get(app, path)[0], 200, path)
        self.assertEqual(get(app, "/api/nope")[0], 404)
        self.assertEqual(browser.handle(app, "GET", "/index.html")["status"], 404)   # pages come from GitHub Pages

    def test_teach_and_chat(self):
        app = make()
        code, res, _ = post(app, "/api/teach", {"text": "A cat is a mammal", "name": "Mark"})
        self.assertEqual(code, 200)
        self.assertTrue(res.get("lesson_id"))
        wall = get(app, "/api/wall")[1]
        self.assertEqual(wall[0]["text"], "A cat is a mammal")
        self.assertEqual(wall[0]["name"], "Mark")
        code, res, _ = post(app, "/api/chat", {"text": "how are you?"})
        self.assertEqual(code, 200)
        self.assertTrue(res["parts"])
        self.assertEqual(post(app, "/api/teach", "not a dict")[0], 400)

    def test_admin_needs_the_token(self):
        app = make()
        self.assertEqual(get(app, "/api/admin/stats")[0], 403)
        self.assertEqual(get(app, "/api/admin/stats", **{"X-Admin-Token": "wrong"})[0], 403)
        code, st, _ = get(app, "/api/admin/stats", **{"X-Admin-Token": app.admin_token})
        self.assertEqual(code, 200)
        self.assertIn("counters", st)
        code, ev, _ = get(app, "/api/admin/events", **{"X-Admin-Token": app.admin_token})
        self.assertEqual(code, 200)
        self.assertIn("events", ev)
        self.assertIn("admin", ev)

    def test_creator_cookie_round_trip(self):
        app = make()
        code, _, r = post(app, "/api/admin/creator", {"on": True, "name": "Mark"}, **{"X-Admin-Token": app.admin_token})
        self.assertEqual(code, 200)
        cookie = r["cookies"][0].split(";")[0]
        self.assertTrue(cookie.startswith("bozo_creator="))
        self.assertTrue(get(app, "/api/state", Cookie=cookie)[1].get("creator"))
        self.assertFalse(get(app, "/api/state")[1].get("creator"))

    def test_ai_settings_change_at_once(self):
        app = make()
        self.assertFalse(app.llm.enabled)
        self.assertEqual(app.set_ai(key="AIzaTESTKEY", cap=30), {"enabled": True, "cap": 30})
        self.assertIs(app.robot.llm, app.llm)
        self.assertIs(app.teacher.llm, app.llm)
        self.assertEqual(get(app, "/api/state")[1]["brain"], "rules + AI")
        self.assertFalse(app.set_ai(key="")["enabled"])
        self.assertEqual(app.set_ai(cap=10 ** 9)["cap"], 5000)

    def test_snapshot_restore_and_catch_up(self):
        app = make()
        post(app, "/api/teach", {"text": "A cat is a mammal"})
        app.tick(T0 + 600)
        self.assertTrue(app.changed())
        data = app.snapshot()
        self.assertFalse(app.changed())
        self.assertTrue(data.startswith(b"SQLite format 3"))
        # the page was closed for two days: a new brain from the saved bytes catches up
        later = T0 + 2 * 86400
        app2 = make(now=later, db_bytes=data)
        app2.tick(later)
        self.assertEqual(len(get(app2, "/api/wall")[1]), 1)
        self.assertGreaterEqual(app2.robot.s["last_ts"], later - 600)
        self.assertTrue(app2.store.events_of("away", T0, 5))
        # import into a third one
        app3 = make()
        app3.restore(data, now=later)
        self.assertEqual(len(get(app3, "/api/wall")[1]), 1)

    def test_wrong_import_file_is_refused(self):
        app = make()
        with self.assertRaises(ValueError):
            app.restore(b"hello, not a database")
        other = os.path.join(tempfile.mkdtemp(), "other.db")
        db = sqlite3.connect(other)
        db.execute("CREATE TABLE x (a)")
        db.commit()
        db.close()
        with self.assertRaises(ValueError):
            app.restore(open(other, "rb").read())
        self.assertEqual(get(app, "/api/state")[0], 200)

    def test_wikimedia_urls_get_origin_for_the_browser(self):
        self.assertEqual(browser.browser_url("https://en.wikipedia.org/w/api.php?action=query"),
                         "https://en.wikipedia.org/w/api.php?action=query&origin=*")
        self.assertEqual(browser.browser_url("https://www.wikidata.org/w/api.php"),
                         "https://www.wikidata.org/w/api.php?origin=*")
        u = "https://en.wikipedia.org/api/rest_v1/page/summary/Cat"
        self.assertEqual(browser.browser_url(u), u)


class SiteFiles(unittest.TestCase):
    def test_files_json_lists_every_robot_module(self):
        """Run python3 tools/site_files.py after adding a file to robot/."""
        with open(os.path.join(ROOT, "web", "browser", "files.json")) as f:
            listed = json.load(f)["files"]
        have = sorted(f for f in os.listdir(os.path.join(ROOT, "robot")) if f.endswith(".py"))
        self.assertEqual(listed, have)

    def test_lock_keeps_only_a_hash(self):
        src = open(os.path.join(ROOT, "web", "browser", "lock.js")).read()
        m = re.search(r'salt: "([0-9a-f]{32})", iterations: (\d+), hash: "([0-9a-f]{64})"', src)
        self.assertTrue(m)
        self.assertGreaterEqual(int(m.group(2)), 100000)

    def test_mac_server_says_it_is_the_server(self):
        app = make()
        h = browser.PageHandler(app, "GET", "/mode.js", {}, "")
        h.do_GET()
        self.assertIn("BOZO_SERVER = true", h.reply["body"])
        with open(os.path.join(ROOT, "web", "mode.js")) as f:
            self.assertIn("BOZO_SERVER = false", f.read())

    def test_pages_load_the_lock_before_anything_else(self):
        for page in ("index.html", "mind.html", "admin.html"):
            html = open(os.path.join(ROOT, "web", page)).read()
            first = re.findall(r'<script[^>]*src="([^"]+)"', html)[:5]
            self.assertEqual(first, ["mode.js", "browser/lock.js", "browser/live.js", "browser/vault.js",
                                     "browser/boot.js"], page)
            self.assertNotIn('src="/', html, page)    # relative paths work on GitHub Pages and the Mac
            self.assertNotIn('href="/', html, page)


class LongRun(unittest.TestCase):
    def test_sixty_days_through_the_browser_bridge(self):
        """Thousands of steps on a fake clock, visitors teaching and chatting through the page API,
        the page 'closed' now and then (saved, reloaded from bytes, caught up)."""
        rng = random.Random(7)
        app = make()
        now = T0
        actions = collections.Counter()
        lo = {k: 100.0 for k in config.NEEDS}
        hi = {k: 0.0 for k in config.NEEDS}
        topics = list(PAGES)
        reloads = 0
        for i in range(60 * 72):                     # 60 days, a tick every 20 minutes
            now += 1200
            if rng.random() < 0.004:                 # the phone was put away for a while
                data = app.snapshot()
                now += rng.randint(2, 40) * 3600
                app = make(now=now, db_bytes=data)
                reloads += 1
            app.tick(now)
            s = app.robot.s
            actions[s["action"]] += 1
            for k in config.NEEDS:
                lo[k], hi[k] = min(lo[k], s[k]), max(hi[k], s[k])
            if rng.random() < 0.02:
                post(app, "/api/teach", {"text": "%s is %s" % (rng.choice(topics), rng.choice(["an animal", "old", "a city"]))})
            if rng.random() < 0.01:
                post(app, "/api/chat", {"text": rng.choice(["hi!", "how are you?", "do you like cats?"])})
        self.assertGreater(reloads, 3)
        self.assertGreaterEqual(len(actions), 6, actions)
        self.assertLess(max(actions.values()) / sum(actions.values()), 0.6, actions)
        for k in config.NEEDS:
            self.assertGreaterEqual(lo[k], 0)
            self.assertLessEqual(hi[k], 100)
            self.assertGreater(hi[k] - lo[k], 15, (k, lo[k], hi[k]))
        self.assertGreater(app.store.count_memories(), 3)
        self.assertEqual(get(app, "/api/state")[0], 200)


if __name__ == "__main__":
    unittest.main()
