"""Bozo in a web browser (the GitHub Pages site). No server: the page runs this
same Python brain inside the browser with Pyodide, in a background worker.

What differs from the Mac version (robot/server.py):
- Requests from the page never touch the network. The worker passes each
  /api/... call to `handle()`, which runs the very same Handler code and returns
  what it would have sent.
- His memory is an SQLite file in the browser's memory. The worker saves it to the
  browser's own storage (IndexedDB) with `snapshot()` and puts it back with
  `BrowserApp(..., db_bytes=...)`. Nothing is sent anywhere.
- No backup folder: the admin page exports and imports the whole memory as a file.
- Research and the optional AI key go out with the browser's own HTTP
  (`install_browser_http()`), to the same fixed APIs as on the Mac.

Everything here except install_browser_http() runs under normal Python too, so the
unit tests cover it.
"""
import io
import json
import os
import sqlite3
import tempfile
import time

from . import config, engine
from .server import App, Handler

VISITOR_IP = "this-browser"      # one browser = one visitor; only ever hashed with the salt
VISITOR_UA = "browser"


class BrowserApp(App):
    """The Mac App, minus the backup folder, plus settings the page can change."""

    def __init__(self, db_path, researcher=None, key="", cap=None, now=None, db_bytes=None,
                 admin_token="browser-admin", llm_transport=None):
        if db_bytes:
            with open(db_path, "wb") as f:
                f.write(db_bytes)
            check_database(db_path)
        self.db_path = db_path
        super().__init__(db_path, researcher=researcher, now=now)
        # one LLM object is shared by every part of him, so a new key works at once
        self.llm.key = (key or "").strip()[:200]
        self.llm.cap = config.LLM_DAILY_CAP if cap is None else max(0, min(int(cap), 5000))
        if llm_transport:
            self.llm.transport = llm_transport
        self.admin_token = admin_token
        self.saved_changes = -1

    def set_ai(self, key=None, cap=None):
        with self.lock:
            if key is not None:
                self.llm.key = str(key).strip()[:200]
            if cap is not None:
                self.llm.cap = max(0, min(int(cap), 5000))
            return {"enabled": self.llm.enabled, "cap": self.llm.cap}

    def tick(self, now=None):
        """Same life loop as the Mac, without the backup folder (export replaces it)."""
        now = now or time.time()
        with self.lock:
            self.robot.advance(now)
            self.robot.maybe_ask_idle(now)
            self.teacher.process_queue(now)
            self.computer.tick(now)
            self.robot.maybe_llm_thought(now)
            self.robot.maybe_plan(now)
            self.robot.s["needs_backup"] = False
            self.robot.save()

    # ------------------------------------------------------------ saving
    def changed(self):
        return self.store.db.total_changes != self.saved_changes

    def snapshot(self):
        """The whole memory as bytes (a normal SQLite file), for the browser's storage or an export."""
        with self.lock:
            self.robot.save()
            fd, path = tempfile.mkstemp(suffix=".db")
            os.close(fd)
            try:
                self.store.backup_to(path)
                with open(path, "rb") as f:
                    data = f.read()
            finally:
                os.remove(path)
            self.saved_changes = self.store.db.total_changes
            return data

    def restore(self, data, now=None):
        """Replace his whole memory with an exported file (the admin page's Import)."""
        now = now or time.time()
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            with open(path, "wb") as f:
                f.write(data)
            check_database(path)
            with self.lock:
                self.store.restore_from(path)
                self.robot.s = self.store.get("state") or engine.new_state(now)
                self.store.admin_log(now, "import", "%d bytes" % len(data))
                self.tick(now)      # he catches up on the time since the export
        finally:
            os.remove(path)
        return True

    def stats(self, now=None):
        """Numbers for the admin page's overview (no visitor text)."""
        now = now or time.time()
        with self.lock:
            st = self.store
            day = engine.day_key(now)
            s = self.robot.s
            return {
                "born_at": s.get("born_at"), "last_ts": s.get("last_ts"),
                "memories": st.count_memories(), "racked": self.robot.active_count(),
                "lessons": st.q("SELECT COUNT(*) AS n FROM lessons")[0]["n"],
                "events": st.q("SELECT COUNT(*) AS n FROM events")[0]["n"],
                "ai_calls_today": st.counter_get("llm_calls", day), "ai_cap": self.llm.cap,
                "ai_on": self.llm.enabled, "lookups_today": st.counter_get("lookups", day),
                "mood": self.robot.mood(now), "action": s.get("action"),
            }


def check_database(path):
    """Refuse a file that isn't one of his memories (a wrong file picked on import)."""
    try:
        db = sqlite3.connect(path)
        try:
            names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            ok = db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        finally:
            db.close()
    except sqlite3.DatabaseError:
        raise ValueError("that file isn't a Bozo memory file")
    if not ok or not {"kv", "memories", "lessons", "events"} <= names:
        raise ValueError("that file isn't a Bozo memory file")


class _Headers(dict):
    """Just enough of http.client.HTTPMessage for Handler: .get() with any letter case."""

    def get(self, key, default=None):
        k = key.lower()
        for name, v in self.items():
            if name.lower() == k:
                return v
        return default


class PageHandler(Handler):
    """The Mac request handler, fed by the worker instead of a socket."""

    def __init__(self, app, method, path, headers, body):
        self.app = app
        self.command = method
        self.path = path
        hdrs = _Headers(headers or {})
        hdrs["User-Agent"] = VISITOR_UA
        raw = (body or "").encode("utf-8")
        if raw:
            hdrs["Content-Length"] = str(len(raw))
        self.headers = hdrs
        self.rfile = io.BytesIO(raw)
        self.client_address = (VISITOR_IP, 0)
        self.reply = None

    def _client_ip(self):
        return VISITOR_IP

    def _is_admin(self):
        # the admin page sits behind the site's password; the worker adds the token
        tok = self.headers.get("X-Admin-Token", "")
        return bool(tok) and tok == self.app.admin_token

    def _send(self, code, body, ctype="application/json", headers=()):
        if isinstance(body, bytes):
            body = body.decode("utf-8", "replace")
        elif ctype == "application/json":
            body = json.dumps(body)
        cookies = [v for k, v in headers if k.lower() == "set-cookie"]
        self.reply = {"status": code, "type": ctype, "body": body, "cookies": cookies}


# Pages and files are served by GitHub Pages itself; only /api/ goes through Python.
def handle(app, method, path, headers=None, body=""):
    """Answer one /api/... request like the Mac server would. Returns a dict for the page."""
    if not path.startswith("/api/"):
        return {"status": 404, "type": "application/json", "body": '{"error": "not found"}', "cookies": []}
    h = PageHandler(app, method, path, headers, body)
    if method == "POST":
        h.do_POST()
    else:
        h.do_GET()
    return h.reply or {"status": 500, "type": "application/json", "body": '{"error": "no reply"}', "cookies": []}


def admin_events(app, limit=100, before=None):
    """His recent event log and the admin action log, newest first."""
    with app.lock:
        args = ()
        where = ""
        if before:
            where, args = "WHERE id < ?", (int(before),)
        ev = app.store.q("SELECT * FROM events %s ORDER BY id DESC LIMIT ?" % where, args + (int(limit),))
        log = app.store.q("SELECT * FROM admin_log ORDER BY id DESC LIMIT 50")
    return {"events": [{"id": e["id"], "at": e["ts"], "type": e["type"], "text": e["text"]} for e in ev],
            "admin": [{"at": a["ts"], "action": a["action"], "target": a["target"]} for a in log]}


# ---------------------------------------------------------------- browser HTTP
WIKI_HOSTS = ("https://en.wikipedia.org/w/api.php", "https://www.wikidata.org/w/api.php")
ALLOWED = ("https://en.wikipedia.org/", "https://www.wikidata.org/",
           "https://generativelanguage.googleapis.com/")
NO_SEND = ("user-agent", "content-length", "host", "connection", "accept-encoding")


def browser_url(url):
    """Wikimedia's action API answers a browser only when asked with origin=*."""
    if url.startswith(WIKI_HOSTS) and "origin=" not in url:
        url += ("&" if "?" in url else "?") + "origin=*"
    return url


def install_browser_http():
    """Inside Pyodide: make urllib.request.urlopen use the browser's own HTTP
    (a synchronous request, allowed in a worker). Only the fixed research and AI
    addresses are allowed; anything else fails like a network error."""
    import email.message
    import urllib.error
    import urllib.request

    import js  # only exists inside Pyodide

    class _Resp(io.BytesIO):
        def __init__(self, data, status, headers):
            super().__init__(data)
            self.status = self.code = status
            self.headers = headers

        def getcode(self):
            return self.status

    def urlopen(req, data=None, timeout=None, **kw):
        if isinstance(req, str):
            req = urllib.request.Request(req, data=data)
        url = req.full_url
        if not url.startswith(ALLOWED):
            raise urllib.error.URLError("address not allowed in the browser")
        url = browser_url(url)
        body = req.data if req.data is not None else data
        xhr = js.XMLHttpRequest.new()
        xhr.open(req.get_method(), url, False)
        if timeout:
            try:
                xhr.timeout = int(float(timeout) * 1000)   # allowed for synchronous requests in a worker
            except Exception:
                pass
        for k, v in req.header_items():
            if k.lower() in NO_SEND:
                if k.lower() == "user-agent" and url.startswith(("https://en.wikipedia.org/", "https://www.wikidata.org/")):
                    xhr.setRequestHeader("Api-User-Agent", v.replace("python-urllib", "browser"))
                continue
            xhr.setRequestHeader(k, v)
        try:
            xhr.send(body.decode("utf-8") if isinstance(body, bytes) else body)
        except Exception as e:   # offline, blocked, timed out
            raise urllib.error.URLError(str(e)[:80])
        status = int(xhr.status or 0)
        if status == 0:
            raise urllib.error.URLError("network")
        hdrs = email.message.Message()
        ra = xhr.getResponseHeader("Retry-After")
        if ra:
            hdrs["Retry-After"] = str(ra)
        raw = str(xhr.responseText or "").encode("utf-8")
        if status >= 400:
            raise urllib.error.HTTPError(url, status, str(xhr.statusText or ""), hdrs, io.BytesIO(raw))
        return _Resp(raw, status, hdrs)

    urllib.request.urlopen = urlopen
