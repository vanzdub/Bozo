"""The one shared Bozo (DESIGN.md s39): locked memory, public snapshot, mailbox, wake-ups."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.parse

from robot import browser, live, mailbox, vault
from robot.research import FakeResearcher
from tests.fixtures import PAGES, synthetic

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import wake  # noqa: E402

KEY = "a" * 64


def make(now=None):
    os.environ.setdefault("BOZO_SALT", "test-salt")
    path = os.path.join(tempfile.mkdtemp(), "robot.db")
    return live.LiveApp(path, researcher=FakeResearcher(PAGES), now=now or time.time())


def mail(path, body, sender="browser-1", at=None, sig=None):
    raw = json.dumps(body)
    return {"id": os.urandom(6).hex(), "path": path, "raw": raw, "from": sender, "at": at or time.time(), "sig": sig}


class Vault(unittest.TestCase):
    def test_round_trip_and_tamper(self):
        data = os.urandom(5000)
        blob = vault.encrypt(data, KEY)
        self.assertNotIn(data[:64], blob)
        self.assertEqual(vault.decrypt(blob, KEY), data)
        self.assertEqual(vault.decrypt(vault.encrypt(b"", KEY), KEY), b"")
        with self.assertRaises(vault.VaultError):
            vault.decrypt(blob, "b" * 64)
        bad = bytearray(blob)
        bad[30] ^= 1
        with self.assertRaises(vault.VaultError):
            vault.decrypt(bytes(bad), KEY)
        with self.assertRaises(vault.VaultError):
            vault.decrypt(b"SQLite format 3\x00" + b"x" * 80, KEY)
        self.assertEqual(len(vault.make_key()), 64)
        self.assertTrue(vault.check_sign("x", vault.sign("x", KEY), KEY))
        self.assertFalse(vault.check_sign("y", vault.sign("x", KEY), KEY))

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_browser_opens_what_python_locked(self):
        data = os.urandom(3000)
        blob = vault.encrypt(data, KEY)
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "b.bzv"), "wb") as f:
            f.write(blob)
        js = """
global.window = {}; require(%s);
const fs = require('fs');
(async () => {
  const buf = fs.readFileSync(%s);
  const out = await window.BozoVault.decrypt(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.length), %s);
  const sig = await window.BozoVault.sign("/api/admin/tell\\n{}", %s);
  let bad = 'ok'; try { await window.BozoVault.decrypt(buf, 'b'.repeat(64)); bad = 'opened'; } catch (e) { bad = 'refused'; }
  console.log(JSON.stringify({hex: Buffer.from(out).toString('hex'), sig, bad}));
})();""" % (json.dumps(os.path.join(ROOT, "web", "browser", "vault.js")), json.dumps(os.path.join(d, "b.bzv")),
             json.dumps(KEY), json.dumps(KEY))
        r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        self.assertEqual(got["hex"], data.hex())
        self.assertEqual(got["sig"], vault.sign("/api/admin/tell\n{}", KEY))
        self.assertEqual(got["bad"], "refused")


class Snapshot(unittest.TestCase):
    def test_public_files_hold_no_hidden_state(self):
        app = make()
        for i, t in enumerate(["A cat is a mammal", "Paris is the capital of France", "The sun is a star"]):
            live.deliver(app, [mail("/api/teach", {"text": t, "name": "Ana"}, sender="b%d" % i)])
        app.tick(time.time() + 600)
        files = live.public_files(app)
        for name in ("state.json", "wall.json", "racks.json", "diary.json", "letters.json", "mind.json", "more.json",
                     "search.json", "map.json", "questions.json", "hello.json", "chat_hello.json", "you.json",
                     "table.json", "research_rack.json", "salvage.json", "whatson.json", "meta.json"):
            self.assertIn(name, files)
            self.assertIsNotNone(files[name], name)
        self.assertEqual(files["wall.json"]["size"], 20)
        self.assertEqual(files["wall.json"]["items"][0]["name"], "Ana")
        text = json.dumps(files)
        for hidden in ('"stocks"', '"levels"', '"fuel"', '"teachers"', '"contributor', "test-salt", "creator_token"):
            self.assertNotIn(hidden, text, hidden)
        # the admin bundle is the only place the numbers go, and it is locked before saving
        b = live.admin_bundle(app)
        self.assertIn("levels", b["stats"])
        self.assertTrue(b["memories"])

    def test_paged_lists_follow_the_cursor(self):
        app = make()
        for i in range(45):
            app.store.x("INSERT INTO lessons (text, name, status, received_at, hidden) VALUES (?,?,?,?,0)",
                        ("lesson number %d" % i, "x", "confirmed", time.time()))
        wall = live.public_files(app)["wall.json"]["items"]
        self.assertEqual(len(wall), 45)
        self.assertEqual(len({w["id"] for w in wall}), 45)


class Mail(unittest.TestCase):
    def test_lessons_keep_their_name_and_sender(self):
        app = make()
        res = live.deliver(app, [mail("/api/teach", {"text": "A dog is a mammal", "name": "Mark"}, sender="b1"),
                                 mail("/api/teach", {"text": "A horse is a mammal", "name": "Lea"}, sender="b2")])
        self.assertEqual([r["status"] for r in res], [200, 200])
        self.assertTrue(res[0]["reply"]["reply"])
        wall = app.wall()
        self.assertEqual({w["name"] for w in wall}, {"Mark", "Lea"})
        whos = {r["contributor"] for r in app.store.q("SELECT contributor FROM lessons")}
        self.assertEqual(len(whos), 2)      # two browsers are two teachers for the fuel rule

    def test_only_fixed_paths_and_signed_admin(self):
        app = make()
        body = {"text": "you got a new lamp"}
        raw = json.dumps(body)
        bad = [mail("/api/admin/tell", body), mail("/api/admin/tell", body, sig="0" * 64), mail("/api/nope", body),
               {"path": "/api/teach", "raw": "x" * 3000, "from": "b"}, {"path": "/api/teach", "raw": "[1]"}, "junk"]
        self.assertTrue(all(r["status"] == 400 for r in live.deliver(app, bad, KEY)))
        good = mail("/api/admin/tell", body, sig=vault.sign("/api/admin/tell\n" + raw, KEY))
        good["raw"] = raw
        self.assertEqual(live.deliver(app, [good], KEY)[0]["status"], 200)
        self.assertEqual(live.deliver(app, [good], None)[0]["status"], 400)     # no key, no admin

    def test_creator_is_the_owners_browser(self):
        app = make()
        raw = json.dumps({"on": True, "name": "Mark"})
        m = mail("/api/admin/creator", {}, sender="owner-browser")
        m["raw"], m["sig"] = raw, vault.sign("/api/admin/creator\n" + raw, KEY)
        live.deliver(app, [m], KEY)
        h = live.MailHandler(app, "GET", "/api/state", {}, "", "owner-browser")
        self.assertTrue(h._is_creator())
        self.assertFalse(live.MailHandler(app, "GET", "/api/state", {}, "", "someone-else")._is_creator())

    def test_firestore_client(self):
        calls = []
        now = 1796500000.0

        def transport(req, timeout=20):
            calls.append((req.get_method(), req.full_url, req.data))
            if req.full_url == mailbox.TOKEN_URL:
                form = urllib.parse.parse_qs(req.data.decode())
                self.assertEqual(form["assertion"][0].count("."), 2)
                return 200, json.dumps({"access_token": "tok", "expires_in": 3600}).encode()
            if req.full_url.endswith(":runQuery"):
                q = json.loads(req.data)["structuredQuery"]
                self.assertEqual(q["from"][0]["collectionId"], "mail")
                doc = {"name": "projects/p/databases/(default)/documents/mail/abc123",
                       "fields": {"path": {"stringValue": "/api/teach"}, "raw": {"stringValue": '{"text":"hi"}'},
                                  "from": {"stringValue": "b1"}, "at": {"timestampValue": "2026-12-06T13:00:00.250Z"}}}
                return 200, json.dumps([{"document": doc}, {"readTime": "x"}]).encode()
            self.assertEqual(req.headers["Authorization"], "Bearer tok")
            return 200, b"{}"

        box = mailbox.FirestoreMail("p", {"client_email": "a@b", "private_key": "k"}, transport=transport,
                                    signer=lambda pem, data: b"sig", clock=lambda: now)
        got = box.new_mail(now - 60)
        self.assertEqual(got[0]["id"], "abc123")
        self.assertAlmostEqual(got[0]["at"], mailbox.from_ts("2026-12-06T13:00:00.250Z"))
        items = mailbox.to_items(got)
        self.assertEqual(items[0]["raw"], '{"text":"hi"}')
        box.answer(got[0]["name"], {"reply": "thanks"})
        meth, url, data = calls[-1]
        self.assertEqual(meth, "PATCH")
        self.assertIn("updateMask.fieldPaths=reply", url)
        self.assertEqual(json.loads(json.loads(data)["fields"]["reply"]["stringValue"]), {"reply": "thanks"})
        self.assertEqual(sum(1 for c in calls if c[1] == mailbox.TOKEN_URL), 1)     # the sign-in is reused


class FakeBox:
    """An in-memory Firestore mailbox."""

    def __init__(self):
        self.items, self.answers = [], {}

    def drop(self, path, body, sender, at):
        i = os.urandom(6).hex()
        self.items.append({"id": i, "name": "mail/" + i, "path": path, "raw": json.dumps(body), "from": sender, "at": at})

    def new_mail(self, after, limit=mailbox.MAX_PER_WAKE):
        return [dict(m, done=m["id"] in self.answers) for m in sorted(self.items, key=lambda m: m["at"]) if m["at"] > after][:limit]

    def answer(self, name, reply):
        self.answers[name.split("/")[-1]] = reply

    def tidy(self, before):
        return 0


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


class WakeUps(unittest.TestCase):
    def setUp(self):
        os.environ["BOZO_VAULT_KEY"] = KEY
        os.environ["BOZO_SALT"] = "test-salt"
        self.live = tempfile.mkdtemp()
        seed = make(now=time.time() - 3600)
        os.makedirs(os.path.join(self.live, "vault"))
        with open(os.path.join(self.live, "vault", "robot.bzv"), "wb") as f:
            f.write(vault.encrypt(seed.snapshot(), KEY))

    def test_one_wake_up_reads_mail_and_saves_locked(self):
        box, clock = FakeBox(), Clock(time.time())
        box.drop("/api/teach", {"text": "A cat is a mammal", "name": "Zoe"}, "b1", clock.t - 100)
        box.drop("/api/chat", {"text": "hello bozo"}, "b2", clock.t - 50)
        out = wake.main(["--live", self.live, "--minutes", "3"], researcher=FakeResearcher(PAGES), box=box,
                        clock=clock, sleep=clock.sleep)
        self.assertEqual(len(box.answers), 2)
        self.assertTrue(all(isinstance(r, dict) for r in box.answers.values()))
        with open(os.path.join(self.live, "vault", "robot.bzv"), "rb") as f:
            blob = f.read()
        self.assertFalse(blob.startswith(b"SQLite"))
        self.assertTrue(vault.decrypt(blob, KEY).startswith(b"SQLite format 3"))
        with open(os.path.join(self.live, "public", "wall.json")) as f:
            wall = json.load(f)
        self.assertEqual(wall["items"][0]["name"], "Zoe")
        with open(os.path.join(self.live, "public", "admin.bzv"), "rb") as f:
            self.assertIn("stats", json.loads(vault.decrypt(f.read(), KEY)))
        self.assertGreaterEqual(out["memories"], 1)
        # the same mail is not read twice
        wake.main(["--live", self.live, "--minutes", "1"], researcher=FakeResearcher(PAGES), box=box,
                  clock=clock, sleep=clock.sleep)
        with open(os.path.join(self.live, "public", "wall.json")) as f:
            self.assertEqual(sum(1 for w in json.load(f)["items"] if w["name"] == "Zoe"), 1)

    def test_he_reads_on_his_own_during_wake_ups(self):
        """A week of half-hourly wake-ups with nobody visiting: he keeps living and researching."""
        clock = Clock(time.time())
        res = FakeResearcher(synthetic(300))
        outs = []
        for i in range(7 * 48):
            outs.append(wake.main(["--live", self.live, "--minutes", "6"], researcher=res, box=FakeBox(),
                                  clock=clock, sleep=clock.sleep))
            clock.t += 24 * 60       # the timer comes back about 30 minutes after the last start
        actions = {o["action"] for o in outs}
        self.assertGreater(len(actions), 3, actions)
        # he sat at his computer and looked things up on his own, several times a day
        self.assertGreater(outs[-1]["searches"] + outs[-1]["readings"], 7, "he never researched on his own")
        for o in outs:
            for k, v in o["needs"].items():
                self.assertTrue(0 <= v <= 100, (k, v))


if __name__ == "__main__":
    unittest.main()
