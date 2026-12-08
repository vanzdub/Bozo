"""The one shared Bozo (DESIGN.md section 39).

Added 2026-12-06 at the owner's request: "I want bozo to be 1 file, anyone can visit
him to view his progress from when we started". Every visitor sees the same Bozo.

How it works, with no server and nothing paid:
- A GitHub Actions timer wakes him (tools/wake.py). The runner opens his locked
  memory file (robot/vault.py), lets him live in real time for a few minutes
  (needs, moods, his own research at his computer, fact-checking lessons), then
  locks the file again and saves it back to the repo's `bozo-live` branch.
- Between wake-ups, nothing runs. The next wake-up replays the time in between,
  like the Mac version did after the computer was off.
- Before saving, the runner writes what the website shows as plain JSON files
  (`public/`), made by the very same request handler the Mac and the browser use.
  The website reads those files. Hidden state never leaves the locked file.
- Things visitors send (lessons with their name, chat, gifts, votes) and the owner's
  admin actions arrive as mail items, which the runner replays through the same
  handler on his next wake-up (`deliver()`).
"""
import json
import time

from . import config, explore, vault
from .browser import BrowserApp, PageHandler, admin_events
from .engine import rack_state

# paged lists: (endpoint, page size, most items kept in the snapshot)
PAGED = (("wall", 20, 400), ("readings", 20, 500), ("racks", config.RACKS_PAGE, 400), ("diary", 10, 200), ("letters", 4, 60))
# one-shot views, made for "a visitor he hasn't met"
SINGLE = ("state", "mind", "more", "whatson", "salvage", "table", "research_rack", "map", "questions",
          "hello", "chat/hello", "you")
MAIL_PATHS = ("/api/teach", "/api/chat", "/api/leave", "/api/upgrade", "/api/note")
ADMIN_PREFIX = "/api/admin/"
NEWCOMER = "someone-new"        # the "who" used for the public views: a visitor he hasn't met


class MailHandler(PageHandler):
    """The browser handler, but each mail item keeps its own sender, so the fuel rule
    still counts different teachers. `sender` is the visitor's random browser id,
    and is only ever hashed with the salt."""

    def __init__(self, app, method, path, headers, body, sender, admin=False):
        super().__init__(app, method, path, headers, body)
        self.sender = ("v:" + str(sender or "unknown"))[:80]
        self.admin = admin

    def _client_ip(self):
        return self.sender

    def _is_admin(self):
        return self.admin

    def _is_creator(self):
        # the owner marks their browser from the admin page; on the shared Bozo that is their sender id
        mine = self.app.store.get("creator_sender", "")
        return bool(mine) and mine == self.sender


def _call(handler):
    if handler.command == "POST":
        handler.do_POST()
    else:
        handler.do_GET()
    r = handler.reply or {"status": 500, "body": "{}"}
    try:
        return r["status"], json.loads(r["body"])
    except ValueError:
        return r["status"], None


def view(app, path, who=NEWCOMER, admin=False):
    """One GET through the real handler, as a given visitor. Returns the decoded JSON."""
    code, body = _call(MailHandler(app, "GET", path, {}, "", who, admin=admin))
    return body if code == 200 else None


def search_index(app, now, limit=600):
    """What the site's search box looks through, without asking the brain (explore.search shape)."""
    st = app.store
    out = []
    for m in st.memories("hidden=0 AND superseded_by IS NULL", (), order="id DESC", limit=limit):
        out.append({"type": "dream" if m["kind"] == "dream" else "memory", "id": m["id"], "text": m["text"],
                    "topic": m["topic"], "verdict": m["verdict"], "kind": m["kind"],
                    "by": m.get("teacher_name") or ("Bozo" if m["kind"] in ("dream", "belief") else "a visitor"),
                    "at": m.get("racked_at") or m.get("created_at"), "state": rack_state(m, now),
                    "forgotten": bool(m.get("forgotten_at")), "racked": bool(m.get("racked_at"))})
    for l in st.q("SELECT id, text, name, status, received_at FROM lessons WHERE hidden=0 AND "
                  "status NOT IN ('rejected') ORDER BY id DESC LIMIT ?", (limit,)):
        out.append({"type": "lesson", "id": l["id"], "text": l["text"], "by": l["name"] or "a visitor",
                    "verdict": l["status"], "at": l["received_at"]})
    for d in st.q("SELECT id, ts, sol, text FROM diary ORDER BY id DESC LIMIT ?", (200,)):
        out.append({"type": "diary", "id": d["id"], "text": d["text"], "sol": d["sol"], "at": d["ts"]})
    return {"stop": sorted(explore.STOP), "max_q": explore.MAX_Q, "items": out}


def public_files(app, now=None):
    """Everything the website shows, as {file name: JSON-able}. Nothing hidden goes in here:
    every file is what the public handler would answer anyone who asked."""
    now = now or time.time()
    files = {}
    for name in SINGLE:
        files[name.replace("/", "_") + ".json"] = view(app, "/api/" + name)
    for name, size, cap in PAGED:
        items, before = [], None
        while len(items) < cap:
            page = view(app, "/api/%s%s" % (name, "?before=%d" % before if before else ""))
            if not page:
                break
            items += page
            ids = [p.get("id") for p in page if isinstance(p.get("id"), int)]
            if len(page) < size or not ids or min(ids) == before:
                break
            before = min(ids)
        files[name + ".json"] = {"paged": True, "size": size, "items": items}
    with app.lock:
        files["search.json"] = search_index(app, now)
    files["meta.json"] = {"saved_at": now, "version": 1}
    return files


def admin_bundle(app, now=None):
    """What the admin page shows. Locked with the vault key before it is saved."""
    now = now or time.time()
    out = {"saved_at": now, "extra": app.stats(now), "events": admin_events(app, limit=300)}
    for name in ("stats", "memories", "wants"):
        out[name] = view(app, ADMIN_PREFIX + name, admin=True)
    return out


def check_mail(item, key):
    """Is this mail item one we will replay? Returns (method, path, body, sender, admin) or None.
    Mail is untrusted: only the fixed visitor paths, or admin paths signed with the vault key."""
    if not isinstance(item, dict):
        return None
    path = str(item.get("path") or "")
    raw = item.get("raw")
    if not isinstance(raw, str):
        raw = json.dumps(item.get("body"))
    if len(raw) > 2000:
        return None
    try:
        body = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(body, dict):
        return None
    sender = str(item.get("from") or "")[:64]
    if path in MAIL_PATHS:
        return "POST", path, raw, sender, False
    if path.startswith(ADMIN_PREFIX) and key and vault.check_sign(path + "\n" + raw, item.get("sig"), key):
        return "POST", path, raw, sender or "owner", True
    return None


def deliver(app, items, key=None):
    """Replay mail through the real handler, oldest first. Returns one result per item."""
    out = []
    for item in sorted(items, key=lambda i: (i.get("at") or 0) if isinstance(i, dict) else 0):
        ok = check_mail(item, key)
        if not ok:
            out.append({"id": item.get("id") if isinstance(item, dict) else None, "status": 400, "reply": None})
            continue
        method, path, raw, sender, admin = ok
        h = MailHandler(app, method, path, {"Content-Type": "application/json"}, raw, sender, admin)
        code, body = _call(h)
        if admin and path == ADMIN_PREFIX + "creator" and code == 200:
            on = bool(json.loads(raw).get("on"))
            app.store.put("creator_sender", h.sender if on else "")
        out.append({"id": item.get("id"), "status": code, "reply": body})
    return out


AWAKE_GAP_MINUTES = 180    # gaps up to this long between wake-ups count as time he was awake


class LiveApp(BrowserApp):
    """The shared Bozo during one wake-up on the GitHub runner.

    Between two wake-ups (about half an hour) nobody ran him, but he wasn't switched
    off either: the timer is how he lives now. So on waking, the minutes in between are
    lived one by one with the whole life loop, his own research at his computer
    included (the Mac's catch-up skips reading, because there a gap meant the computer
    was off). Only a longer gap, when GitHub's timer stalled, falls back to that catch-up.
    """

    def __init__(self, db_path, researcher=None, key="", cap=None, now=None, db_bytes=None, llm_transport=None):
        super().__init__(db_path, researcher=researcher, key=key, cap=cap, now=now, db_bytes=db_bytes,
                         admin_token="", llm_transport=llm_transport)

    def tick(self, now=None):
        now = now or time.time()
        last = self.robot.s.get("last_ts") or now
        gap = (now - last) / 60.0
        if 1 < gap <= AWAKE_GAP_MINUTES:
            step = config.STEP_MINUTES * 60
            t = last + step
            while t < now:
                super().tick(t)
                t += step
        super().tick(now)
