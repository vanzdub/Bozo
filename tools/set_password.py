#!/usr/bin/env python3
"""Set the password for the website version (GitHub Pages).

    python3 tools/set_password.py            # asks for the new password (not shown, not saved)

Writes web/browser/lock.js with a random salt and a PBKDF2-SHA256 hash of the
password. The password itself is never written anywhere. Commit lock.js and push.

This is a light lock only: the website is static files, so anyone who can read
those files can try passwords offline or read the code behind the lock.
"""
import getpass
import hashlib
import os
import secrets
import sys

ITERATIONS = 310000
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "browser", "lock.js")


def lock_js(password, salt=None, iterations=ITERATIONS):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations).hex()
    return ("// Made by tools/set_password.py. Only a salted hash of the site password is kept here.\n"
            'window.BOZO_LOCK = { salt: "%s", iterations: %d, hash: "%s" };\n' % (salt, iterations, digest))


def main():
    pw = os.environ.get("BOZO_SITE_PASSWORD") or getpass.getpass("New site password: ")
    if len(pw) < 6:
        sys.exit("Use at least 6 characters.")
    if not os.environ.get("BOZO_SITE_PASSWORD") and getpass.getpass("Again: ") != pw:
        sys.exit("The two didn't match. Nothing changed.")
    with open(OUT, "w") as f:
        f.write(lock_js(pw))
    print("Saved web/browser/lock.js. Commit and push it to change the website's password.")


if __name__ == "__main__":
    main()
