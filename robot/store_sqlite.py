"""SQLite storage for Phase 1. All persistence goes through this class so a
Firestore version can replace it later with the same methods.

Collections map 1:1 to future Firestore collections: state (kv), memories,
lessons, contributors, research_cache, research_queue, events, counters,
admin_log. JSON fields are stored as text.
"""
import json
import os
import sqlite3
import threading
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS memories (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT, verdict TEXT, text TEXT, topic TEXT, normalized TEXT, fingerprint TEXT,
  confidence REAL, base_strength REAL, half_life_days REAL, hl_mult REAL DEFAULT 1,
  created_at REAL, last_recalled_at REAL, racked_at REAL, forgotten_at REAL,
  hidden INTEGER DEFAULT 0, teacher_hash TEXT, teacher_name TEXT,
  sources TEXT, facts TEXT, note TEXT, drawing TEXT, fuel REAL DEFAULT 0,
  links TEXT, times_taught INTEGER DEFAULT 1, teachers TEXT, lesson_id INTEGER,
  superseded_by INTEGER
);
CREATE INDEX IF NOT EXISTS mem_fp ON memories(fingerprint);
CREATE INDEX IF NOT EXISTS mem_topic ON memories(topic);
CREATE INDEX IF NOT EXISTS mem_rack ON memories(racked_at);
CREATE TABLE IF NOT EXISTS lessons (
  id INTEGER PRIMARY KEY AUTOINCREMENT, received_at REAL, text TEXT, name TEXT,
  contributor TEXT, kind TEXT, status TEXT, verdict TEXT, memory_id INTEGER,
  reply TEXT, topic TEXT, hidden INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS les_time ON lessons(received_at);
CREATE TABLE IF NOT EXISTS contributors (
  hash TEXT, day TEXT, lessons INTEGER DEFAULT 0, raw_credit REAL DEFAULT 0,
  PRIMARY KEY (hash, day)
);
CREATE TABLE IF NOT EXISTS bans (hash TEXT PRIMARY KEY, at REAL);
CREATE TABLE IF NOT EXISTS research_cache (topic TEXT PRIMARY KEY, fetched_at REAL, ok INTEGER, result TEXT);
CREATE TABLE IF NOT EXISTS research_queue (lesson_id INTEGER PRIMARY KEY, attempts INTEGER, next_try_at REAL);
CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, type TEXT, text TEXT);
CREATE TABLE IF NOT EXISTS counters (name TEXT, day TEXT, value REAL, PRIMARY KEY (name, day));
CREATE TABLE IF NOT EXISTS diary (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, sol INTEGER, text TEXT,
  signal_minutes REAL, held INTEGER DEFAULT 0, by_ai INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS salvage (id INTEGER PRIMARY KEY AUTOINCREMENT, left_at REAL, day TEXT, kind TEXT,
  place TEXT, contributor TEXT, name TEXT, status TEXT, found_at REAL, note TEXT);
CREATE INDEX IF NOT EXISTS salv_status ON salvage(status, place);
CREATE TABLE IF NOT EXISTS readings (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, session INTEGER,
  title TEXT, description TEXT, extract TEXT, url TEXT, came_from TEXT, why TEXT, links TEXT, drawing TEXT,
  reminded INTEGER);
CREATE INDEX IF NOT EXISTS read_title ON readings(title);
CREATE TABLE IF NOT EXISTS sketches (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, reading_id INTEGER,
  session INTEGER, title TEXT, description TEXT, text TEXT, url TEXT, why TEXT, came_from TEXT, drawing TEXT);
CREATE TABLE IF NOT EXISTS visits (hash TEXT, day TEXT, PRIMARY KEY (hash, day));
CREATE TABLE IF NOT EXISTS letters (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, sol INTEGER, week INTEGER,
  text TEXT, by_ai INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS admin_log (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, action TEXT, target TEXT);
"""

JSON_FIELDS = ("sources", "facts", "drawing", "links", "teachers")


def _row(r):
    if r is None:
        return None
    d = dict(r)
    for k in JSON_FIELDS:
        if k in d and isinstance(d[k], str):
            try:
                d[k] = json.loads(d[k])
            except ValueError:
                d[k] = None
    return d


class Store:
    def __init__(self, path):
        self.path = path
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self._migrate()
        self.db.commit()

    # columns added after the first release: (table, column, type)
    LATER_COLUMNS = [("lessons", "answer_to", "TEXT")]

    def _migrate(self):
        for table, col, typ in self.LATER_COLUMNS:
            have = [r[1] for r in self.db.execute("PRAGMA table_info(%s)" % table)]
            if col not in have:
                self.db.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, col, typ))

    # ------------------------------------------------------------ low level
    def q(self, sql, args=()):
        with self.lock:
            return [_row(r) for r in self.db.execute(sql, args).fetchall()]

    def one(self, sql, args=()):
        rows = self.q(sql, args)
        return rows[0] if rows else None

    def x(self, sql, args=()):
        with self.lock:
            cur = self.db.execute(sql, args)
            self.db.commit()
            return cur.lastrowid

    # ------------------------------------------------------------ key/value
    def get(self, key, default=None):
        r = self.one("SELECT value FROM kv WHERE key=?", (key,))
        return json.loads(r["value"]) if r else default

    def put(self, key, value):
        self.x("INSERT OR REPLACE INTO kv VALUES (?,?)", (key, json.dumps(value)))

    # ------------------------------------------------------------ counters
    def counter_get(self, name, day):
        r = self.one("SELECT value FROM counters WHERE name=? AND day=?", (name, day))
        return r["value"] if r else 0

    def counter_add(self, name, day, n):
        self.x("INSERT INTO counters VALUES (?,?,?) ON CONFLICT(name,day) DO UPDATE SET value=value+?",
               (name, day, n, n))

    # ------------------------------------------------------------ events
    def event(self, ts, type_, text):
        self.x("INSERT INTO events (ts,type,text) VALUES (?,?,?)", (ts, type_, text[:300]))

    def recent_events(self, n=15):
        return self.q("SELECT * FROM events ORDER BY id DESC LIMIT ?", (n,))

    def events_of(self, type_, since, limit=50):
        return self.q("SELECT * FROM events WHERE type=? AND ts > ? ORDER BY id DESC LIMIT ?", (type_, since, limit))

    def events_since(self, ts, limit=500):
        return self.q("SELECT * FROM events WHERE ts > ? ORDER BY id ASC LIMIT ?", (ts, limit))

    def diary_add(self, ts, sol, text, signal_minutes, held, by_ai):
        return self.x("INSERT INTO diary (ts,sol,text,signal_minutes,held,by_ai) VALUES (?,?,?,?,?,?)",
                      (ts, sol, text, signal_minutes, 1 if held else 0, 1 if by_ai else 0))

    def diary(self, before=None, limit=10):
        if before:
            return self.q("SELECT * FROM diary WHERE id < ? ORDER BY id DESC LIMIT ?", (before, limit))
        return self.q("SELECT * FROM diary ORDER BY id DESC LIMIT ?", (limit,))

    def prune_events(self, keep=5000):
        self.x("DELETE FROM events WHERE id < (SELECT MAX(id) FROM events) - ?", (keep,))

    # ------------------------------------------------------------ his own reading (robot/computer.py)
    def add_reading(self, **r):
        for k in ("links", "drawing"):
            if k in r and not isinstance(r[k], str):
                r[k] = json.dumps(r[k])
        return self.x("INSERT INTO readings (%s) VALUES (%s)" % (",".join(r), ",".join("?" * len(r))),
                      tuple(r.values()))

    def update_reading(self, rid, **fields):
        for k in ("links", "drawing"):
            if k in fields and not isinstance(fields[k], str):
                fields[k] = json.dumps(fields[k])
        self.x("UPDATE readings SET %s WHERE id=?" % ",".join("%s=?" % k for k in fields),
               tuple(fields.values()) + (rid,))

    def readings(self, where="1=1", args=(), limit=20):
        # links and drawing are JSON fields, decoded by _row like the memories' ones
        return self.q("SELECT * FROM readings WHERE %s ORDER BY id DESC LIMIT ?" % where, tuple(args) + (limit,))

    def count_readings(self, where="1=1", args=()):
        return self.one("SELECT COUNT(*) AS n FROM readings WHERE %s" % where, args)["n"]

    def prune_readings(self, keep=500):
        self.x("DELETE FROM readings WHERE id < (SELECT MAX(id) FROM readings) - ?", (keep,))

    # ------------------------------------------------------------ his research rack (robot/sketches.py)
    def add_sketch(self, **r):
        if "drawing" in r and not isinstance(r["drawing"], str):
            r["drawing"] = json.dumps(r["drawing"])
        return self.x("INSERT INTO sketches (%s) VALUES (%s)" % (",".join(r), ",".join("?" * len(r))),
                      tuple(r.values()))

    def sketches(self, where="1=1", args=(), limit=20):
        return self.q("SELECT * FROM sketches WHERE %s ORDER BY id DESC LIMIT ?" % where, tuple(args) + (limit,))

    def count_sketches(self, where="1=1", args=()):
        return self.one("SELECT COUNT(*) AS n FROM sketches WHERE %s" % where, args)["n"]

    def prune_sketches(self, keep):
        self.x("DELETE FROM sketches WHERE id <= (SELECT MAX(id) FROM sketches) - ?", (keep,))

    # ------------------------------------------------------------ memories
    def add_memory(self, m):
        m = dict(m)
        for k in JSON_FIELDS:
            if k in m and not isinstance(m[k], str):
                m[k] = json.dumps(m[k])
        cols = ",".join(m)
        return self.x("INSERT INTO memories (%s) VALUES (%s)" % (cols, ",".join("?" * len(m))),
                      tuple(m.values()))

    def update_memory(self, mid, **fields):
        for k in JSON_FIELDS:
            if k in fields and not isinstance(fields[k], str):
                fields[k] = json.dumps(fields[k])
        sets = ",".join("%s=?" % k for k in fields)
        self.x("UPDATE memories SET %s WHERE id=?" % sets, tuple(fields.values()) + (mid,))

    def memory(self, mid):
        return self.one("SELECT * FROM memories WHERE id=?", (mid,))

    def delete_memory(self, mid):
        self.x("DELETE FROM memories WHERE id=?", (mid,))

    def memories(self, where="1=1", args=(), order="id DESC", limit=1000000):
        return self.q("SELECT * FROM memories WHERE %s ORDER BY %s LIMIT ?" % (where, order),
                      tuple(args) + (limit,))

    def count_memories(self, where="1=1", args=()):
        return self.one("SELECT COUNT(*) AS n FROM memories WHERE %s" % where, args)["n"]

    def candidates_for(self, topic, normalized_words, limit=300):
        """Memories that might be a duplicate: same topic, or sharing a word."""
        like = [w for w in normalized_words.split()[:4] if len(w) > 2]
        cond = "topic = ?" + "".join(" OR normalized LIKE ?" for _ in like)
        args = [topic] + ["%" + w + "%" for w in like]
        return self.memories("(%s) AND superseded_by IS NULL AND kind != 'dream'" % cond, args, limit=limit)

    # ------------------------------------------------------------ lessons
    def add_lesson(self, **l):
        cols = ",".join(l)
        return self.x("INSERT INTO lessons (%s) VALUES (%s)" % (cols, ",".join("?" * len(l))), tuple(l.values()))

    def update_lesson(self, lid, **fields):
        sets = ",".join("%s=?" % k for k in fields)
        self.x("UPDATE lessons SET %s WHERE id=?" % sets, tuple(fields.values()) + (lid,))

    def lesson(self, lid):
        return self.one("SELECT * FROM lessons WHERE id=?", (lid,))

    # ------------------------------------------------------------ contributors
    def contributor_day(self, h, day):
        r = self.one("SELECT * FROM contributors WHERE hash=? AND day=?", (h, day))
        return r or {"hash": h, "day": day, "lessons": 0, "raw_credit": 0.0}

    def contributor_add(self, h, day, lessons=0, credit=0.0):
        self.x("INSERT INTO contributors VALUES (?,?,?,?) ON CONFLICT(hash,day) DO UPDATE "
               "SET lessons=lessons+?, raw_credit=raw_credit+?", (h, day, lessons, credit, lessons, credit))

    def distinct_contributors(self, day):
        return self.one("SELECT COUNT(*) AS n FROM contributors WHERE day=? AND raw_credit>0", (day,))["n"]

    def is_banned(self, h):
        return self.one("SELECT 1 AS b FROM bans WHERE hash=?", (h,)) is not None

    def ban(self, h, now):
        self.x("INSERT OR REPLACE INTO bans VALUES (?,?)", (h, now))

    # ------------------------------------------------------------ research
    def cache_get(self, topic):
        r = self.one("SELECT * FROM research_cache WHERE topic=?", (topic,))
        if r:
            r["result"] = json.loads(r["result"]) if r["result"] else None
        return r

    def cache_put(self, topic, now, ok, result):
        self.x("INSERT OR REPLACE INTO research_cache VALUES (?,?,?,?)",
               (topic, now, 1 if ok else 0, json.dumps(result) if result else None))

    def queue_add(self, lesson_id, now):
        self.x("INSERT OR IGNORE INTO research_queue VALUES (?,?,?)", (lesson_id, 0, now))

    def queue_due(self, now, n):
        return self.q("SELECT * FROM research_queue WHERE next_try_at<=? ORDER BY next_try_at LIMIT ?", (now, n))

    def queue_retry(self, lesson_id, attempts, next_try_at):
        self.x("UPDATE research_queue SET attempts=?, next_try_at=? WHERE lesson_id=?",
               (attempts, next_try_at, lesson_id))

    def queue_done(self, lesson_id):
        self.x("DELETE FROM research_queue WHERE lesson_id=?", (lesson_id,))

    def queue_len(self):
        return self.one("SELECT COUNT(*) AS n FROM research_queue")["n"]

    # ------------------------------------------------------------ admin + backups
    def admin_log(self, now, action, target):
        self.x("INSERT INTO admin_log (ts,action,target) VALUES (?,?,?)", (now, action, str(target)[:200]))

    def backup_to(self, path):
        with self.lock:
            dst = sqlite3.connect(path)
            self.db.backup(dst)
            dst.close()

    def restore_from(self, path):
        with self.lock:
            src = sqlite3.connect(path)
            src.backup(self.db)
            src.close()


def make_backup(store, folder, now=None, keep_days=14):
    """Copy the database to folder/robot-YYYYmmdd-HHMM.db and prune old copies."""
    now = now or time.time()
    os.makedirs(folder, exist_ok=True)
    name = time.strftime("robot-%Y%m%d-%H%M.db", time.localtime(now))
    path = os.path.join(folder, name)
    store.backup_to(path)
    for f in os.listdir(folder):
        p = os.path.join(folder, f)
        if f.startswith("robot-") and f.endswith(".db") and now - os.path.getmtime(p) > keep_days * 86400:
            os.remove(p)
    return name
