#!/usr/bin/env python3
"""One wake-up of the shared Bozo (DESIGN.md section 39). Run by .github/workflows/bozo-wake.yml.

    python3 tools/wake.py --live live --minutes 6 [--push]

`live/` is a checkout of the repo's `bozo-live` branch:
    vault/robot.bzv     his whole memory, locked with BOZO_VAULT_KEY (robot/vault.py)
    public/*.json       what the website shows, made by the public request handler
    public/admin.bzv    what the admin page shows, locked with the same key

He opens his memory, catches up on the time since the last wake-up, reads his mail
(robot/mailbox.py), then lives in real time for --minutes (his own research at his
computer, fact-checking lessons, chatting back), saving every few minutes. With
--push each save is pushed to `bozo-live` as one fresh commit, so the branch never
grows a long history of old memory files.

Environment (GitHub secrets): BOZO_VAULT_KEY (required), BOZO_SALT, BOZO_AI_KEY,
BOZO_AI_CAP, FIREBASE_SERVICE_ACCOUNT (the JSON key), FIREBASE_PROJECT.
Standard library only, plus the git and openssl commands the runner already has.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from robot import config, live, mailbox, vault  # noqa: E402

TICK_SECONDS = 20
MAIL_SECONDS = 60
SAVE_SECONDS = 300
SEED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "live-seed", "robot.bzv")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def load(live_dir, key):
    path = os.path.join(live_dir, "vault", "robot.bzv")
    if not os.path.exists(path):
        path = SEED
        log("first wake-up: starting from the seed memory in live-seed/")
    with open(path, "rb") as f:
        return vault.decrypt(f.read(), key)


def save(app, live_dir, key, push=False, now=None):
    now = now or time.time()
    os.makedirs(os.path.join(live_dir, "vault"), exist_ok=True)
    pub = os.path.join(live_dir, "public")
    os.makedirs(pub, exist_ok=True)
    data = app.snapshot()
    with open(os.path.join(live_dir, "vault", "robot.bzv"), "wb") as f:
        f.write(vault.encrypt(data, key))
    for name, obj in live.public_files(app, now).items():
        with open(os.path.join(pub, name), "w") as f:
            json.dump(obj, f, separators=(",", ":"))
    with open(os.path.join(pub, "admin.bzv"), "wb") as f:
        f.write(vault.encrypt(json.dumps(live.admin_bundle(app, now)).encode(), key))
    if push:
        git_push(live_dir, "Bozo saved at %s" % time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(now)))


def git_push(live_dir, message):
    """One fresh commit with no parents, force-pushed: the branch is a snapshot, not a history."""
    g = ["git", "-C", live_dir]
    subprocess.run(g + ["add", "-A"], check=True)
    tree = subprocess.run(g + ["write-tree"], check=True, capture_output=True, text=True).stdout.strip()
    commit = subprocess.run(g + ["commit-tree", tree, "-m", message], check=True, capture_output=True,
                            text=True).stdout.strip()
    for attempt in range(4):
        r = subprocess.run(g + ["push", "-q", "-f", "origin", commit + ":refs/heads/bozo-live"])
        if r.returncode == 0:
            return
        time.sleep(2 ** attempt * 2)
    log("push failed; the next save will try again")


def make_mailbox():
    sa = os.environ.get("FIREBASE_SERVICE_ACCOUNT", "").strip()
    if not sa:
        return None
    try:
        return mailbox.FirestoreMail(os.environ.get("FIREBASE_PROJECT", "").strip(), sa)
    except (ValueError, KeyError):
        log("FIREBASE_SERVICE_ACCOUNT isn't a service-account JSON key; no mail this time")
        return None


def read_mail(app, box, key, now):
    """Deliver new mail and answer each item. Returns how many were read."""
    after = float(app.store.get("mail_after", 0) or 0)
    # look back a little: mail stamped just before the last read may only have landed after it
    got = [m for m in box.new_mail(max(0.0, after - 120)) if not m.get("done")]
    if not got:
        return 0
    items = mailbox.to_items(got)
    results = live.deliver(app, items, key)
    by_id = {r["id"]: r for r in results}
    for it in items:
        r = by_id.get(it["id"]) or {"status": 400, "reply": None}
        reply = r["reply"] if r["status"] == 200 else {"ok": False, "reply": "*static* ...that one didn't reach me."}
        try:
            box.answer(it["name"], reply)
        except Exception:
            traceback.print_exc()
    app.store.put("mail_after", max(after, max(it["at"] or 0 for it in items)))
    app.robot.save()
    return len(items)


def main(argv=None, researcher=None, box=None, clock=time.time, sleep=time.sleep):
    """`researcher`, `box`, `clock` and `sleep` are for tests and simulations (no network, fake time)."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--live", default="live")
    ap.add_argument("--minutes", type=float, default=6)
    ap.add_argument("--push", action="store_true")
    a = ap.parse_args(argv)
    key = os.environ.get("BOZO_VAULT_KEY", "").strip()
    if not key:
        sys.exit("BOZO_VAULT_KEY is not set (add it under Settings > Secrets and variables > Actions)")
    data = load(a.live, key)
    fd, db = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    cap = os.environ.get("BOZO_AI_CAP", "").strip()
    start = clock()
    app = live.LiveApp(db, researcher=researcher, key=os.environ.get("BOZO_AI_KEY", ""),
                       cap=int(cap) if cap.isdigit() else None, db_bytes=data, now=start)
    box = box if box is not None else make_mailbox()
    log("awake. last saved %s" % time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(app.robot.s.get("last_ts") or start)))
    app.tick(start)                       # catch up on the time since the last wake-up
    deadline = start + a.minutes * 60
    next_mail = next_save = start
    stopped = False
    try:
        while True:
            now = clock()
            if box and now >= next_mail:
                try:
                    n = read_mail(app, box, key, now)
                    if n:
                        log("read %d mail" % n)
                except Exception:
                    traceback.print_exc()
                next_mail = now + MAIL_SECONDS
            try:
                app.tick(now)
            except Exception:
                traceback.print_exc()
            if now >= next_save + SAVE_SECONDS and now < deadline - 30:
                save(app, a.live, key, a.push, now)
                next_save = now
                log("saved")
            if now >= deadline:
                break
            sleep(min(TICK_SECONDS, max(1, deadline - now)))
    except KeyboardInterrupt:          # Ctrl+C on a Mac (tools/home.py): save first, then stop
        stopped = True
        log("stopping; saving him first")
    if box:
        try:
            box.tidy(clock() - mailbox.KEEP_DAYS * 86400)
        except Exception:
            traceback.print_exc()
    end = clock()
    save(app, a.live, key, a.push, end)
    s = app.robot.s
    out = {"mood": app.robot.mood(end), "action": s.get("action"), "memories": app.store.count_memories(),
           "active": app.robot.active_count(), "needs": {k: round(s[k]) for k in config.NEEDS},
           "readings": app.store.q("SELECT COUNT(*) AS n FROM readings")[0]["n"],
           "searches": app.store.q("SELECT COUNT(*) AS n FROM events WHERE type='browse'")[0]["n"]}
    log("asleep again. mood %s, doing %s" % (out["mood"], out["action"]))
    app.store.db.close()
    os.remove(db)
    if stopped:
        raise KeyboardInterrupt
    return out


if __name__ == "__main__":
    main()
