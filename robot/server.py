"""Local web server (standard library only).

Public:  GET /  /api/state  /api/wall  /api/racks  /api/research_rack     POST /api/teach  /api/chat
         GET /api/chat/hello (he speaks first)  GET /api/more  POST /api/upgrade (2026-12-06 features)
Admin:   GET /admin and /api/admin/*  (only from this computer + admin token)

The life loop runs in a background thread on the real clock.
"""
import json
import os
import re
import secrets
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import explore
from . import beliefs, belongings, body, brain, cafe, character, config, dreams, engine, faces, fixit, fuel, garden, letter, life, mars, mirror, moods, neighbour, notes, pet, planner, promises, quirks, safety, salvage, sketches, upgrades, wants, weather, whatson
from .engine import Robot, day_key
from .lessons import STATUS_TEXT, Teacher, public_memory
from .chat import Chat
from .computer import Computer, public_reading, history as computer_history
from .llm import LLM
from .research import WikiResearcher
from .store_sqlite import Store, make_backup

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/draw.js": ("draw.js", "text/javascript"), "/style.css": ("style.css", "text/css"),
          "/admin": ("admin.html", "text/html"), "/admin.js": ("admin.js", "text/javascript"),
          "/world.js": ("world.js", "text/javascript"),
          "/greenhouse3d.js": ("greenhouse3d.js", "text/javascript"), "/world_more.js": ("world_more.js", "text/javascript"), "/more.js": ("more.js", "text/javascript"), "/gh_layout.js": ("gh_layout.js", "text/javascript"), "/ui.js": ("ui.js", "text/javascript"), "/extras.js": ("extras.js", "text/javascript"),
          "/mind": ("mind.html", "text/html"), "/mind.js": ("mind.js", "text/javascript"),
          "/index.html": ("index.html", "text/html"), "/mind.html": ("mind.html", "text/html"),
          "/admin.html": ("admin.html", "text/html"),
          "/browser/boot.js": ("browser/boot.js", "text/javascript"), "/browser/lock.js": ("browser/lock.js", "text/javascript"),
          "/browser/live.js": ("browser/live.js", "text/javascript"), "/browser/vault.js": ("browser/vault.js", "text/javascript"),
          "/vendor/three.module.min.js": ("vendor/three.module.min.js", "text/javascript"),
          "/vendor/GLTFLoader.js": ("vendor/GLTFLoader.js", "text/javascript"),
          "/vendor/BufferGeometryUtils.js": ("vendor/BufferGeometryUtils.js", "text/javascript")}
MODEL_PATH = re.compile(r"^/models/([a-z0-9_-]{1,40})\.glb$")   # Bozo's 3D body, from web/models/
TEXTURE_PATH = re.compile(r"^/textures/([a-z0-9_-]{1,40})\.webp$")   # surfaces baked by tools/realism.py
AI_NOTE = (" and, when enabled, a language model for some sentences and for choosing between "
           "moves the rules allow")
# The pages load /mode.js first. On the website (GitHub Pages) the file web/mode.js says there
# is no server; here the server answers instead, so the page talks to this process.
MODE_JS = b"window.BOZO_SERVER = true;\n"
HONESTY = ("Bozo is a computer program: a rules engine plus memory%s. He is not conscious. "
           "The stranded-robot story is fiction. Facts are checked against Wikipedia and Wikidata.")


def load_salt():
    s = os.environ.get("BOZO_SALT")
    if s:
        return s
    path = ".bozo_salt"
    if os.path.exists(path):
        return open(path).read().strip()
    s = secrets.token_hex(16)
    with open(path, "w") as f:
        f.write(s)
    return s


class App:
    def __init__(self, db_path=config.DB_PATH, researcher=None, llm=None, now=None):
        self.store = Store(db_path)
        self.llm = llm if llm is not None else LLM(self.store)
        self.robot = Robot(self.store, self.llm, now=now)
        self.teacher = Teacher(self.robot, researcher or WikiResearcher(allow_call=self._allow), self.llm)
        self.chat = Chat(self.teacher)
        self.computer = Computer(self.robot, self.teacher.researcher)
        self.lock = threading.RLock()
        self.salt = load_salt()
        self.admin_token = os.environ.get("BOZO_ADMIN_TOKEN") or secrets.token_urlsafe(18)
        self.last_backup = self.store.get("last_backup_at", 0)

    def _allow(self):
        return self.teacher.allow_call()

    # ------------------------------------------------------------ the life loop
    def tick(self, now=None):
        now = now or time.time()
        with self.lock:
            self.robot.advance(now)
            self.robot.maybe_ask_idle(now)
            self.teacher.process_queue(now)
            self.computer.tick(now)
            self.robot.maybe_llm_thought(now)
            self.robot.maybe_plan(now)
            if self.robot.s.get("needs_backup") or now - self.last_backup > 6 * 3600:
                try:
                    make_backup(self.store, config.BACKUP_DIR, now)
                    self.last_backup = now
                    self.store.put("last_backup_at", now)
                except OSError as e:
                    print("[backup] failed:", e)
                self.robot.s["needs_backup"] = False
            self.robot.save()

    def loop(self):
        while True:
            try:
                self.tick()
            except Exception:
                traceback.print_exc()
            time.sleep(config.LOOP_SECONDS)

    # ------------------------------------------------------------ public views
    def state(self, now=None):
        now = now or time.time()
        with self.lock:
            r = self.robot
            s = r.s
            active = r.active_count()
            structures = [name for need, name in config.STRUCTURES if active >= need]
            ev = self.store.recent_events(10)
            return {
                "thought": s["thought"], "mood": r.mood(now), "action": s["action"],
                "needs": {k: round(s[k]) for k in config.NEEDS},
                "night": engine.is_night(now), "daylight": engine.is_daylight(now),
                "world": fuel.world_effects(s["stocks"]), "structures": structures,
                "skill": round(r.skill(), 3),
                "question": (s.get("question") or {}).get("text", ""),
                "mars": self.mars_view(now),
                "body": {"condition": body.condition(s["wear"]), "parts": s["parts"],
                         "glitch": r.glitching(now) or "", "worn": body.complaints(s.get("parts_wear") or {}, 2),
                         "by_part": body.public_parts(s.get("parts_wear") or {})},
                "weather": weather.public(now, s), "garden": garden.public(s, now),
                "neighbour": neighbour.public(s, now), "quirk": quirks.public(s, now),
                "fixit": fixit.public(s, now), "dream": dreams.tell_line(s, now),
                "events": [{"t": e["ts"], "text": e["text"]} for e in ev],
                "work": self.work_view(),
                "why": s.get("why", ""), "chosen_by": s.get("chosen_by", "rules"),
                "place": planner.PLACES.get(s["action"], ""),
                "hoard": salvage.hoard(self.store),
                "belongings": belongings.public(s), "admiring": belongings.admiring(s, now),
                "computer": self.computer.view(now),
                "sketching": (s.get("sketch") or {}).get("title", "") if s["action"] == "draw" else "",
                "pet": pet.public(s), "whats_on": whatson.public(now),
                "cafe": cafe.public(s, now),
                "life": life.public(r, now),       # the 2026-12-06 features the 3D world and status strip show
                "brain": "rules + AI" if self.llm.enabled else "rules",
                "honesty": HONESTY % (AI_NOTE if self.llm.enabled else ""),
                "now": now,
            }

    def mind(self, now=None):
        """The public 'his mind' page: what he's doing and why, what he wonders, wants and feels."""
        now = now or time.time()
        with self.lock:
            r, s = self.robot, self.robot.s
            plan = s.get("plan") or {}
            unsure = []
            for m in self.store.memories(
                    "forgotten_at IS NULL AND hidden=0 AND superseded_by IS NULL AND "
                    "(kind='belief' OR verdict IN ('partly','unclear','unverified'))", order="id DESC", limit=6):
                c = m.get("confidence") or 0
                unsure.append({"text": m["text"], "topic": m["topic"], "by": m.get("teacher_name") or "a visitor",
                               "how_sure": "just my own guess" if m["kind"] == "belief" else
                               "not sure at all" if c < 0.3 else "not quite sure" if c < 0.7 else "fairly sure",
                               "why": m.get("note") or ""})
            puzzles = [{"text": m["text"], "topic": m["topic"]} for m in self.store.memories(
                "kind='puzzle' AND forgotten_at IS NULL AND hidden=0", order="id DESC", limit=4)]
            today = engine.day_key(now)
            day_start = now - 86400
            mems = self.store.memories(
                "forgotten_at IS NULL AND hidden=0 AND superseded_by IS NULL AND racked_at IS NOT NULL "
                "AND kind NOT IN ('puzzle','dream','belief')", limit=3000)
            ranked = sorted(((engine.strength(m, now), m) for m in mems), key=lambda x: -x[0])
            def mem(x):
                st_, m = x
                return {"text": m["text"], "topic": m["topic"], "strength": round(st_, 2),
                        "how": "clear as day" if st_ > 0.8 else "still clear" if st_ > 0.5
                        else "getting fuzzy" if st_ > 0.3 else "almost gone",
                        "by": m.get("teacher_name") or "a visitor"}
            fuzzy = [mem(x) for x in reversed(ranked[-3:]) if x[0] <= 0.5] if len(ranked) > 3 else []
            clear = [mem(x) for x in ranked[:3]]
            shifts = [{"at": e["ts"], "text": e["text"]} for e in self.store.events_of("mood", now - 7 * 86400, 12)]
            arc = moods.arc(sorted([e for e in self.store.events_of("mood", day_start, 30)], key=lambda e: e["id"]))
            return {
                "now": now, "mood": r.mood(now), "action": s["action"],
                "place": planner.PLACES.get(s["action"], ""), "verb": planner.VERBS.get(s["action"], s["action"]),
                "why": s.get("why", ""), "chosen_by": s.get("chosen_by", "rules"),
                "plan": [planner.VERBS.get(a, a) for a in plan.get("moves") or []],
                "question": (s.get("question") or {}).get("text", ""),
                "unsure": unsure, "puzzles": puzzles,
                "beliefs": beliefs.public(s),
                "belief_changes": [{"at": e["ts"], "text": e["text"]}
                                   for e in self.store.events_of("belief", now - 30 * 86400, 6)],
                "memory": {"kept": len(mems), "clear": clear, "fuzzy": fuzzy,
                           "forgot_month": self.store.count_memories(
                               "forgotten_at > ? AND kind NOT IN ('puzzle','dream','belief')", (now - 30 * 86400,)),
                           "dreams": self.store.count_memories("kind='dream' AND forgotten_at IS NULL")},
                "needs": {k: round(s.get(k, 0)) for k in ("battery", "curiosity", "confusion", "loneliness")},
                "asleep": s["action"] == "sleep",
                "wants": wants.public(s), "belongings": belongings.public(s),
                "habits": [{"line": h["line"], "since": h["since"]} for h in s.get("habits") or []],
                "quirks": quirks.public(s, now), "dreams": dreams.public(s), "weather": weather.public(now, s),
                "garden": garden.public(s, now), "neighbour": neighbour.public(s, now),
                "body": {"condition": body.condition(s["wear"]), "parts": s["parts"],
                         "by_part": body.public_parts(s.get("parts_wear") or {})},
                "who": character.FIXED, "character": character.public(s), "mirror": mirror.public(s, now),
                "thinking": brain.public(r, now),
                "promises": promises.public(s), "pet": pet.public(s),
                "mood_today": arc, "mood_line": moods.arc_line(arc), "shifts": shifts,
                "told": [{"at": e["ts"], "text": e["text"]} for e in self.store.events_of("told", now - 30 * 86400, 5)],
                "salvage": salvage.public(self.store, now, belongings.hoard_max(s)),
                "reading": [public_reading(x) for x in self.store.readings(limit=8)],
                "reading_today": self.computer.pages_today(now),
                "brain": "rules + AI" if self.llm.enabled else "rules",
                "honesty": HONESTY % (AI_NOTE if self.llm.enabled else ""),
                "day": today,
            }

    def hello(self, who, now=None):
        """On page load: how well he knows this visitor (by hash only) and any promise he kept for them.
        Only looking at the page doesn't count as a visit; telling them the news does mark it as told."""
        now = now or time.time()
        with self.lock:
            lv = faces.level(self.store, who) if not self.store.is_banned(who) else "new"
            news = [promises.report_line(p) for p in promises.told(self.robot, who, now)] if who else []
            d = dreams.tell_line(self.robot.s, now)     # this morning he tells everyone his dream
            if d:
                news.append(d)
            if news:
                self.robot.save()
            objs, places = salvage.allowed(lv)
            return {"level": lv, "level_text": faces.WORDS[lv], "days": faces.days(self.store, who),
                    "news": news, "objects": objs, "places": places}

    def work_view(self):
        """His workbench: lessons arriving on his terminal, being drawn and racked."""
        s = self.robot.s
        work = s.get("work") or []
        topics = []
        for mid in work[:4]:
            m = self.store.memory(mid)
            if m:
                topics.append(m["topic"][:40])
        return {"working": bool(s.get("working") and s["action"] == "sort_racks" and work),
                "count": len(work), "bench": min(len(work), config.WORKBENCH),
                "line": max(0, len(work) - config.WORKBENCH), "topics": topics,
                "id": work[0] if work else 0, "left": max(0, round(s.get("left", 0)))}

    def mars_view(self, now):
        s = self.robot.s
        sig = mars.earth_mars(now)
        st = s.get("storm") if self.robot.storm_strength(now) else None
        h = mars.mars_hour(now)
        return {"sol": mars.sols_between(s.get("born_at", now), now) + 1, "clock": config.DAY_CLOCK,
                "time": "%02d:%02d" % (int(h), int((h % 1) * 60)),
                "signal_minutes": round(sig["minutes"]), "conjunction": sig["conjunction"],
                "storm": st["kind"] if st else "", "storm_strength": st["strength"] if st else 0}

    def wall(self, before=None, limit=20):
        where = "hidden=0 AND status NOT IN ('rejected')"
        args = []
        if before:
            where += " AND id < ?"
            args.append(int(before))
        rows = self.store.q("SELECT * FROM lessons WHERE %s ORDER BY id DESC LIMIT ?" % where, tuple(args) + (limit,))
        out = []
        for l in rows:
            src, pic = None, None
            if l.get("memory_id"):
                m = self.store.memory(l["memory_id"])
                if m and m.get("sources"):
                    src = m["sources"][0]
                if m and not m.get("hidden") and l["status"] not in ("checking", "pending", "duplicate"):
                    pic = m.get("drawing")     # his idea of what he was taught and looked up
            out.append({"id": l["id"], "text": l["text"], "name": l["name"] or "a visitor",
                        "status": l["status"], "badge": STATUS_TEXT.get(l["status"], l["status"]),
                        "reply": l.get("reply") or "", "at": l["received_at"], "source": src,
                        "answer_to": l.get("answer_to") or "", "drawing": pic})
        return out

    def table(self, now=None):
        """Lessons he has (or is still checking) but hasn't sorted onto a rack yet."""
        now = now or time.time()
        rows = self.store.memories("racked_at IS NULL AND hidden=0 AND superseded_by IS NULL AND "
                                   "forgotten_at IS NULL AND kind NOT IN ('puzzle')", order="id DESC", limit=24)
        place = {mid: i for i, mid in enumerate(self.robot.s.get("work") or [])}
        rows.sort(key=lambda m: place.get(m["id"], 10 ** 6))
        out = []
        for m in rows[:12]:
            d = public_memory(m, now)
            i = place.get(m["id"])
            d["place"] = ("checking it..." if m["verdict"] == "pending" else
                          "waiting for him to sort" if i is None else
                          "working on it now" if i == 0 else
                          "on his workbench" if i < config.WORKBENCH else "in line, #%d" % (i - config.WORKBENCH + 1))
            out.append(d)
        return out

    def racks(self, before=None, limit=config.RACKS_PAGE, now=None):
        now = now or time.time()
        where = "racked_at IS NOT NULL AND hidden=0 AND superseded_by IS NULL"
        args = []
        if before:
            where += " AND id < ?"
            args.append(int(before))
        rows = self.store.memories(where, args, order="id DESC", limit=min(int(limit), 48))
        return [public_memory(m, now) for m in rows]


class Handler(BaseHTTPRequestHandler):
    app = None
    server_version = "Bozo"
    sys_version = ""

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json", headers=()):
        data = body if isinstance(body, bytes) else (json.dumps(body) if ctype == "application/json" else body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data: blob:; style-src 'self'; script-src 'self'; "
                         "connect-src 'self' blob:; frame-ancestors 'none'")
        self.send_header("Cache-Control", "no-store")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _client_ip(self):
        if os.environ.get("BOZO_TRUST_PROXY") == "1":
            fwd = self.headers.get("X-Forwarded-For", "")
            if fwd:
                return fwd.split(",")[0].strip()
        return self.client_address[0]

    def _who(self):
        from .safety import contributor_hash
        return contributor_hash(self.app.salt, self._client_ip(), self.headers.get("User-Agent", ""))

    def _is_admin(self):
        local = self.client_address[0] in ("127.0.0.1", "::1")
        token = self.headers.get("X-Admin-Token", "")
        return local and secrets.compare_digest(token, self.app.admin_token)

    def _is_creator(self):
        """The owner's browser, marked from the admin page. A typed name never counts."""
        from http.cookies import SimpleCookie
        tok = self.app.store.get("creator_token", "")
        if not tok:
            return False
        try:
            c = SimpleCookie(self.headers.get("Cookie", ""))
        except Exception:
            return False
        got = c["bozo_creator"].value if "bozo_creator" in c else ""
        return bool(got) and secrets.compare_digest(got, tok)

    def _json_body(self, max_bytes=4096):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > max_bytes:
            return None
        try:
            return json.loads(self.rfile.read(n).decode("utf-8", "replace"))
        except ValueError:
            return None

    def _query(self):
        out = {}
        if "?" in self.path:
            from urllib.parse import parse_qs
            for k, v in parse_qs(self.path.split("?", 1)[1]).items():
                out[k] = v[0][:100]
        return out

    # ------------------------------------------------------------ GET
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        app = self.app
        try:
            if path == "/mode.js":
                return self._send(200, MODE_JS, "text/javascript")
            if path in STATIC:
                if path.startswith("/admin") and self.client_address[0] not in ("127.0.0.1", "::1"):
                    return self._send(404, {"error": "not found"})
                name, ctype = STATIC[path]
                with open(os.path.join(WEB, name), "rb") as f:
                    return self._send(200, f.read(), ctype)
            m = MODEL_PATH.match(path)
            if m:
                fp = os.path.join(WEB, "models", m.group(1) + ".glb")
                if not os.path.isfile(fp):
                    return self._send(404, {"error": "not found"})
                with open(fp, "rb") as f:
                    return self._send(200, f.read(), "model/gltf-binary")
            m = TEXTURE_PATH.match(path)
            if m:
                fp = os.path.join(WEB, "textures", m.group(1) + ".webp")
                if not os.path.isfile(fp):
                    return self._send(404, {"error": "not found"})
                with open(fp, "rb") as f:
                    return self._send(200, f.read(), "image/webp")
            q = self._query()
            if path == "/api/state":
                st = app.state()
                if self._is_creator():
                    st["creator"] = True
                    st["creator_name"] = app.store.get("creator_name", "")
                return self._send(200, st)
            if path == "/api/wall":
                return self._send(200, app.wall(q.get("before") if (q.get("before") or "").isdigit() else None))
            if path == "/api/diary":
                b = q.get("before") or ""
                with app.lock:
                    rows = app.store.diary(int(b) if b.isdigit() else None)
                return self._send(200, [{"id": d["id"], "at": d["ts"], "sol": d["sol"], "text": d["text"],
                                         "minutes": round(d["signal_minutes"] or 0), "held": bool(d["held"])}
                                        for d in rows])
            if path == "/api/mind":
                return self._send(200, app.mind())
            if path == "/api/hello":       # who is this visitor to him, and does he have news for them?
                return self._send(200, app.hello(self._who()))
            if path == "/api/chat/hello":  # he speaks first when the chat opens (once per conversation)
                with app.lock:
                    return self._send(200, app.chat.greet(self._who(), creator=self._is_creator()))
            if path == "/api/you":         # what he remembers about this visitor, for this visitor only
                with app.lock:
                    return self._send(200, faces.about(app.robot, self._who(), time.time()))
            if path == "/api/more":         # the "Him" and "His world" tabs (robot/life.py): read-only
                with app.lock:
                    return self._send(200, life.more(app.robot, time.time(), self._who()))
            if path == "/api/letters":
                b = q.get("before") or ""
                with app.lock:
                    return self._send(200, letter.public(app.store, int(b) if b.isdigit() else None))
            if path == "/api/whatson":
                now = time.time()
                with app.lock:
                    d = whatson.public(now)
                    d["recent"] = [{"at": e["ts"], "text": e["text"]} for e in app.store.events_of("whatson", now - 14 * 86400, 8)]
                return self._send(200, d)
            if path == "/api/salvage":
                with app.lock:
                    return self._send(200, salvage.public(app.store, time.time()))
            if path == "/api/table":
                with app.lock:
                    return self._send(200, app.table())
            if path == "/api/research_rack":     # his own drawings of what he read (robot/sketches.py)
                n = q.get("limit") or ""
                with app.lock:
                    return self._send(200, sketches.rack(app.store, time.time(), int(n) if n.isdigit() else None))
            if path == "/api/search":           # explore modules (robot/explore.py): read-only
                with app.lock:
                    return self._send(200, explore.search(app.store, q.get("q") or "", time.time()))
            if path == "/api/map":
                with app.lock:
                    return self._send(200, explore.memory_map(app.store, time.time()))
            if path == "/api/questions":
                with app.lock:
                    return self._send(200, explore.board(app.robot, app.store, time.time()))
            if path == "/api/readings":        # everything he read on his computer (robot/computer.py)
                b = q.get("before") or ""
                with app.lock:
                    return self._send(200, computer_history(app.store, int(b) if b.isdigit() else None))
            if path == "/api/racks":
                b, n = q.get("before"), q.get("limit") or ""
                return self._send(200, app.racks(b if b and b.isdigit() else None,
                                                 int(n) if n.isdigit() else config.RACKS_PAGE))
            if path.startswith("/api/admin/"):
                if not self._is_admin():
                    return self._send(403, {"error": "admin only"})
                return self._admin_get(path, q)
            return self._send(404, {"error": "not found"})
        except Exception:
            traceback.print_exc()
            return self._send(500, {"error": "something went wrong"})

    # ------------------------------------------------------------ POST
    def do_POST(self):
        path = self.path.split("?", 1)[0]
        app = self.app
        try:
            body = self._json_body()
            if body is None or not isinstance(body, dict):
                return self._send(400, {"error": "bad request"})
            if path == "/api/teach":
                from .safety import contributor_hash
                who = contributor_hash(app.salt, self._client_ip(), self.headers.get("User-Agent", ""))
                text = body.get("text") if isinstance(body.get("text"), str) else ""
                name = body.get("name") if isinstance(body.get("name"), str) else ""
                with app.lock:
                    res = app.teacher.teach(text, name, who)
                    app.teacher.process_queue()
                    app.robot.save()
                    if res.get("lesson_id"):
                        l = app.store.lesson(res["lesson_id"])
                        res["status"], res["reply"] = l["status"], l["reply"]
                        res["badge"] = STATUS_TEXT.get(l["status"], l["status"])
                return self._send(200, res)
            if path == "/api/chat":
                from .safety import contributor_hash
                who = contributor_hash(app.salt, self._client_ip(), self.headers.get("User-Agent", ""))
                text = body.get("text") if isinstance(body.get("text"), str) else ""
                name = body.get("name") if isinstance(body.get("name"), str) else ""
                with app.lock:
                    res, job = app.chat.prepare(text, name, who, creator=self._is_creator())
                    if job:
                        app.chat.finish(res, job)
                    if res.get("lesson_id"):
                        res["badge"] = STATUS_TEXT.get(res.get("status"), res.get("status"))
                    app.robot.save()
                return self._send(200, res)
            if path == "/api/leave":
                from .safety import contributor_hash
                who = contributor_hash(app.salt, self._client_ip(), self.headers.get("User-Agent", ""))
                if app.store.is_banned(who):
                    return self._send(200, {"ok": False, "message": "thank you!"})
                now = time.time()
                name = safety.check_name(body.get("name") if isinstance(body.get("name"), str) else "")
                with app.lock:
                    ok, msg = salvage.leave(app.store, str(body.get("kind", ""))[:20], str(body.get("place", ""))[:20],
                                            who, name, now, day_key(now), faces.level(app.store, who))
                    if ok:
                        faces.note(app.robot, who, now)
                        app.robot.save()
                return self._send(200, {"ok": ok, "message": msg})
            if path == "/api/note":         # a Wikipedia page left on his computer (robot/notes.py)
                who = self._who()
                now = time.time()
                with app.lock:
                    ok, key = notes.leave(app.robot, who, body.get("name") if isinstance(body.get("name"), str) else "",
                                          body.get("text") if isinstance(body.get("text"), str) else "", now)
                    if ok:
                        faces.note(app.robot, who, now)
                    app.robot.save()
                    return self._send(200, {"ok": ok, "message": notes.MESSAGES.get(key, "..."),
                                            "notes": notes.public(app.robot.s, now)})
            if path == "/api/upgrade":      # one vote per visitor per round, from the fixed list (robot/upgrades.py)
                who = self._who()
                if app.store.is_banned(who):
                    return self._send(200, {"ok": False, "message": "thank you!"})
                now = time.time()
                with app.lock:
                    ok, msg = upgrades.vote(app.robot, who, str(body.get("key", ""))[:20], now)
                    if ok:
                        faces.note(app.robot, who, now)
                        app.robot.save()
                return self._send(200, {"ok": ok, "message": msg})
            if path.startswith("/api/admin/"):
                if not self._is_admin():
                    return self._send(403, {"error": "admin only"})
                return self._admin_post(path, body)
            return self._send(404, {"error": "not found"})
        except Exception:
            traceback.print_exc()
            return self._send(500, {"error": "something went wrong"})

    # ------------------------------------------------------------ admin
    def _admin_get(self, path, q):
        app, now = self.app, time.time()
        if path == "/api/admin/memories":
            where, args = "1=1", []
            if q.get("q"):
                where += " AND (text LIKE ? OR topic LIKE ?)"
                args += ["%" + q["q"] + "%"] * 2
            rows = app.store.memories(where, args, limit=200)
            out = []
            for m in rows:
                d = public_memory(m, now)
                d.update(hidden=m["hidden"], forgotten=bool(m.get("forgotten_at")), fuel=round(m.get("fuel") or 0, 3),
                         racked=bool(m.get("racked_at")), lesson_id=m.get("lesson_id"), teachers=len(m.get("teachers") or []))
                out.append(d)
            return self._send(200, out)
        if path == "/api/admin/stats":
            day = day_key(now)
            names = ["lookups", "cache_hits", "cache_misses", "llm_calls", "llm_speech", "llm_chat", "llm_act", "fuel"] + \
                ["rejected_" + r for r in ("too_long", "too_short", "blocked_word", "instructions", "link",
                                           "personal_data", "gibberish", "slow_down", "daily_limit", "global_limit")]
            with app.lock:
                return self._send(200, {
                    "day": day, "counters": {n: app.store.counter_get(n, day) for n in names},
                    "levels": {k: round(v, 3) for k, v in fuel.levels(app.robot.s["stocks"]).items()},
                    "queue": app.store.queue_len(), "active_racks": app.robot.active_count(),
                    "memories": app.store.count_memories(), "teachers_today": app.store.distinct_contributors(day),
                    "needs": {k: round(app.robot.s[k], 1) for k in config.NEEDS},
                    "ai_actions": {k: app.robot.s.get(k, 0) for k in ("plans_made", "plans_failed", "ai_picks", "moves_refused")},
                })
        if path == "/api/admin/events":     # his event log and the admin action log
            from .browser import admin_events
            b = q.get("before") or ""
            return self._send(200, admin_events(app, 100, int(b) if b.isdigit() else None))
        if path == "/api/admin/wants":
            with app.lock:
                return self._send(200, wants.public(app.robot.s))
        if path == "/api/admin/backups":
            files = sorted(f for f in os.listdir(config.BACKUP_DIR) if f.endswith(".db")) \
                if os.path.isdir(config.BACKUP_DIR) else []
            return self._send(200, files[::-1])
        return self._send(404, {"error": "not found"})

    def _admin_post(self, path, body):
        app, now = self.app, time.time()
        mid = body.get("id")
        with app.lock:
            if path == "/api/admin/hide" and isinstance(mid, int):
                app.store.update_memory(mid, hidden=1 if body.get("hidden", True) else 0)
                app.store.admin_log(now, "hide" if body.get("hidden", True) else "unhide", mid)
                return self._send(200, {"ok": True})
            if path == "/api/admin/hide_lesson" and isinstance(mid, int):
                app.store.update_lesson(mid, hidden=1)
                app.store.admin_log(now, "hide_lesson", mid)
                return self._send(200, {"ok": True})
            if path == "/api/admin/wipe" and isinstance(mid, int):
                return self._send(200, {"ok": app.teacher.wipe(mid, now)})
            if path == "/api/admin/verdict" and isinstance(mid, int):
                return self._send(200, {"ok": app.teacher.override(mid, str(body.get("verdict")), now)})
            if path == "/api/admin/ban" and isinstance(mid, int):
                l = app.store.lesson(mid)
                if not l:
                    return self._send(404, {"ok": False})
                app.store.ban(l["contributor"], now)
                app.store.x("UPDATE lessons SET hidden=1 WHERE contributor=?", (l["contributor"],))
                app.store.admin_log(now, "ban_from_lesson", mid)
                return self._send(200, {"ok": True})
            if path == "/api/admin/creator":
                # mark (or forget) this browser as Bozo's creator: a random secret in a cookie
                if body.get("on", True):
                    tok = app.store.get("creator_token", "") or secrets.token_urlsafe(32)
                    app.store.put("creator_token", tok)
                    app.store.put("creator_name", safety.check_name(body.get("name") or "")[:24])
                    app.store.admin_log(now, "creator_on", 0)
                    return self._send(200, {"ok": True}, headers=[(
                        "Set-Cookie", "bozo_creator=%s; Path=/; Max-Age=31536000; HttpOnly; SameSite=Strict" % tok)])
                app.store.put("creator_token", "")
                app.store.admin_log(now, "creator_off", 0)
                return self._send(200, {"ok": True}, headers=[(
                    "Set-Cookie", "bozo_creator=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")])
            if path == "/api/admin/want" and isinstance(mid, int):
                note = safety.check_text(body.get("note") or "", 140)[0] or "" if body.get("note") else ""
                w = wants.grant(app.robot, mid, now, note) if body.get("grant", True) else wants.let_go(app.robot, mid, now)
                app.store.admin_log(now, "want_grant" if body.get("grant", True) else "want_drop", mid)
                app.robot.save()
                return self._send(200, {"ok": bool(w)})
            if path == "/api/admin/tell":
                text, why = safety.check_text(body.get("text") or "", 140)
                if not text:
                    return self._send(400, {"ok": False, "error": why or "empty"})
                app.store.event(now, "told", "my creator told me: " + text)
                app.robot.s["thought"] = ("my creator says: " + text)[:160]
                app.robot.visited(now)
                app.store.admin_log(now, "tell", text[:60])
                app.robot.save()
                return self._send(200, {"ok": True})
            if path == "/api/admin/backup":
                return self._send(200, {"ok": True, "name": make_backup(app.store, config.BACKUP_DIR, now)})
            if path == "/api/admin/restore":
                name = str(body.get("name", ""))
                if not re.fullmatch(r"robot-\d{8}-\d{4}\.db", name) or \
                        not os.path.exists(os.path.join(config.BACKUP_DIR, name)):
                    return self._send(400, {"ok": False, "error": "unknown backup"})
                make_backup(app.store, config.BACKUP_DIR, now + 60)   # safety copy first
                app.store.restore_from(os.path.join(config.BACKUP_DIR, name))
                app.robot.s = app.store.get("state") or engine.new_state(now)
                app.store.admin_log(now, "restore", name)
                return self._send(200, {"ok": True})
        return self._send(404, {"error": "not found"})


def main():
    app = App()
    Handler.app = app
    app.tick()  # catch up on time spent offline
    threading.Thread(target=app.loop, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1" if os.environ.get("BOZO_PUBLIC") != "1" else "0.0.0.0",
                               config.PORT), Handler)
    print("Bozo the Lost Robot is awake on http://localhost:%d" % config.PORT)
    print("Admin page: http://localhost:%d/admin   admin token: %s" % (config.PORT, app.admin_token))
    print("Brain: %s. Stop with Ctrl+C (he keeps 'living' while off and catches up)." %
          ("rules + AI (capped)" if app.llm.enabled else "rules only"))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        with app.lock:
            app.robot.save()
        print("\nsaved. bye.")
