#!/usr/bin/env python3
"""Run the one shared Bozo on your Mac, awake all the time (owner, 2026-12-07).

    python3 tools/home.py

He lives here in Terminal, day and night, by his own rules (he still charges and
sleeps when his battery or the hour says so). Every few minutes he saves, and the
save goes to the `bozo-live` branch, so the website keeps showing him to everyone
while this Mac is on. Close Terminal or press Ctrl+C to stop him; start him again
with the same command and he catches up on the time he missed.

Keys are read from ~/Documents/Bozo keys.txt ("Name: X" then "Value: Y" lines):
    BOZO_VAULT_KEY      unlocks his memory (required)
    BOZO_SALT           (optional)
    BOZO_GITHUB_TOKEN   a GitHub token that may write to this repo, so his saves
                        reach the website (without it he runs, but the site doesn't update)
Environment variables with the same names win over the file.

His mailbox (visitors' notes on his computer, lessons, chat; robot/mailbox.py) opens when
the Firebase service-account key file is found: the JSON file Firebase downloads
("bozo-780db-firebase-adminsdk-....json") in ~/Documents or ~/Downloads, or a path given as
FIREBASE_KEY_FILE in the keys file. Without it he runs, but visitors' notes don't reach him.
"""
import glob
import json
import os
import re
import subprocess
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import wake  # noqa: E402

KEYS_FILE = os.path.expanduser("~/Documents/Bozo keys.txt")
REPO = "vanzdub/Bozo"
FOREVER_MINUTES = 60 * 24 * 365 * 100


def read_keys(path=KEYS_FILE):
    """Name/Value pairs from the keys file. Never printed."""
    out, name = {}, None
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line.lower().startswith("name:"):
                    name = line[5:].strip()
                elif line.lower().startswith("value:") and name:
                    out[name] = line[6:].strip()
                    name = None
    except OSError:
        pass
    return out


def find_firebase_key(keys, home=None):
    """The service-account JSON (text) for his mailbox, or "" if there isn't one. Never printed."""
    home = home or os.path.expanduser("~")
    paths = [keys.get("FIREBASE_KEY_FILE", "")]
    for folder in ("Documents", "Downloads"):
        paths += sorted(glob.glob(os.path.join(home, folder, "*firebase-adminsdk*.json")), reverse=True)
    for p in paths:
        if not p:
            continue
        try:
            with open(os.path.expanduser(p)) as f:
                text = f.read()
            d = json.loads(text)
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get("type") == "service_account" and d.get("private_key") and d.get("client_email"):
            return text
    return ""


def clean_token(t):
    """Pasting into Terminal can wrap the token in invisible bracketed-paste codes (ESC[200~ ... ESC[201~),
    which break the push URL. A GitHub token is only letters, digits and underscores, so keep just those."""
    t = re.sub(r"\x1b\[[0-9;]*~", "", t or "")
    t = re.sub(r"\[20[01]~", "", t)
    return re.sub(r"[^A-Za-z0-9_]", "", t)


def get_live(live_dir, token):
    """A checkout of the bozo-live branch, fresh from GitHub."""
    pull = "https://github.com/%s.git" % REPO
    if not os.path.isdir(os.path.join(live_dir, ".git")):
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", "bozo-live", pull, live_dir], check=True)
    else:
        g = ["git", "-C", live_dir]
        subprocess.run(g + ["remote", "set-url", "origin", pull], check=True)
        subprocess.run(g + ["fetch", "-q", "--depth", "1", "origin", "bozo-live"], check=True)
        subprocess.run(g + ["reset", "-q", "--hard", "FETCH_HEAD"], check=True)
    if token:
        push = "https://x-access-token:%s@github.com/%s.git" % (token, REPO)
        subprocess.run(["git", "-C", live_dir, "remote", "set-url", "--push", "origin", push], check=True)
    for k, v in (("user.name", "Bozo"), ("user.email", "bozo@users.noreply.github.com")):
        subprocess.run(["git", "-C", live_dir, "config", k, v], check=True)


def main():
    keys = read_keys()
    for name in ("BOZO_VAULT_KEY", "BOZO_SALT", "BOZO_GITHUB_TOKEN"):
        if not os.environ.get(name) and keys.get(name):
            os.environ[name] = keys[name]
    if not os.environ.get("BOZO_VAULT_KEY"):
        sys.exit("I can't find BOZO_VAULT_KEY in %s" % KEYS_FILE)
    token = clean_token(os.environ.get("BOZO_GITHUB_TOKEN", ""))
    if not token and sys.stdin.isatty():
        import getpass
        print("To update the website, paste your GitHub token and press Enter (it stays hidden;"
              " press Enter alone to skip):", flush=True)
        token = clean_token(getpass.getpass("Token: "))
        if token:
            with open(KEYS_FILE, "a") as f:
                f.write("\nName: BOZO_GITHUB_TOKEN\nValue: %s\n" % token)
            print("Saved it in %s. You won't be asked again." % KEYS_FILE, flush=True)
    if not token:
        print("No BOZO_GITHUB_TOKEN: Bozo runs, but the website won't update.", flush=True)
    if not os.environ.get("FIREBASE_SERVICE_ACCOUNT"):
        sa = find_firebase_key(keys)
        if sa:
            os.environ["FIREBASE_SERVICE_ACCOUNT"] = sa
    if os.environ.get("FIREBASE_SERVICE_ACCOUNT"):
        os.environ.setdefault("FIREBASE_PROJECT", "bozo-780db")
        print("Mailbox open: visitors' notes and lessons from the website reach him.", flush=True)
    else:
        print("Mailbox closed: no Firebase key file found in Documents or Downloads, so visitors'"
              " notes from the website can't reach him (see docs/DESIGN.md s41).", flush=True)
    live_dir = os.path.join(ROOT, "live")
    while True:
        try:
            get_live(live_dir, token)
            args = ["--live", live_dir, "--minutes", str(FOREVER_MINUTES)]
            wake.main(args + (["--push"] if token else []))
        except KeyboardInterrupt:
            print("\nBozo is saved. Start him again with: python3 tools/home.py", flush=True)
            return
        except Exception:
            traceback.print_exc()
            print("Something went wrong; restarting him in a minute.", flush=True)
            try:
                time.sleep(60)
            except KeyboardInterrupt:
                return


if __name__ == "__main__":
    main()
