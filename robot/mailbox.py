"""Bozo's mailbox: where visitors' lessons, chat, gifts and votes wait until he wakes up.

Added 2026-12-06; the owner approved using his Firebase project's free (Spark) plan.
The website can't receive anything (GitHub Pages only serves files), so each thing a
visitor sends becomes one small document in Firestore's `mail` collection. The
security rules (firebase/firestore.rules) let anyone *create* a mail item of a fixed
shape and size, and *read one item by its id* (only the sender knows the id, so only
they see Bozo's reply). Nobody can list, change or delete mail from the website.

On each wake-up the runner (tools/wake.py) signs in as a Firebase service account,
reads the new mail, replays it through the same request handler (robot/live.py),
and writes his reply back onto each item. Mail text is untrusted data and goes
through exactly the same safety, length and fact-check rules as on the Mac.

Standard library only. The service-account sign-in needs an RS256 signature, which
Python's standard library can't make, so it uses the `openssl` command that every
GitHub runner (and every Mac) has. Tests pass their own transport and signer.
"""
import base64
import json
import os
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://firestore.googleapis.com/v1/projects/%s/databases/(default)/documents"
SCOPE = "https://www.googleapis.com/auth/datastore"
MAX_PER_WAKE = 60          # more waits for the next wake-up, so a flood can't stall him
REPLY_MAX = 6000
KEEP_DAYS = 14             # answered mail is deleted after this long


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def openssl_sign(pem, data):
    """RS256 with the openssl command line tool (no Python packages needed)."""
    fd, path = tempfile.mkstemp(suffix=".pem")
    try:
        os.chmod(path, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(pem)
        return subprocess.run(["openssl", "dgst", "-sha256", "-sign", path], input=data,
                              capture_output=True, check=True).stdout
    finally:
        os.remove(path)


def _urlopen(req, timeout=20):
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


def ts(at):
    """Unix seconds -> Firestore timestamp text."""
    return datetime.fromtimestamp(at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def from_ts(text):
    t = text.rstrip("Z")
    frac = ""
    if "." in t:
        t, frac = t.split(".", 1)
    sec = datetime.strptime(t, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    return sec + (float("0." + frac[:6]) if frac else 0.0)


def _plain(fields):
    """Firestore's typed fields -> plain values (only the types the mail uses)."""
    out = {}
    for k, v in (fields or {}).items():
        if "stringValue" in v:
            out[k] = v["stringValue"]
        elif "timestampValue" in v:
            out[k] = from_ts(v["timestampValue"])
        elif "booleanValue" in v:
            out[k] = v["booleanValue"]
        elif "integerValue" in v:
            out[k] = int(v["integerValue"])
    return out


class FirestoreMail:
    def __init__(self, project, service_account, transport=None, signer=None, clock=time.time):
        sa = json.loads(service_account) if isinstance(service_account, str) else service_account
        self.project = project or sa.get("project_id")
        self.sa = sa
        self.transport = transport or _urlopen
        self.signer = signer or openssl_sign
        self.clock = clock
        self._token, self._token_until = None, 0

    # ------------------------------------------------------------ sign-in
    def token(self):
        now = int(self.clock())
        if self._token and now < self._token_until - 60:
            return self._token
        head = _b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
        claims = _b64(json.dumps({"iss": self.sa["client_email"], "scope": SCOPE, "aud": TOKEN_URL,
                                  "iat": now, "exp": now + 3600}).encode())
        sig = _b64(self.signer(self.sa["private_key"], (head + "." + claims).encode()))
        body = urllib.parse.urlencode({"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                                       "assertion": head + "." + claims + "." + sig}).encode()
        req = urllib.request.Request(TOKEN_URL, data=body, method="POST",
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
        _, raw = self.transport(req)
        d = json.loads(raw)
        self._token, self._token_until = d["access_token"], now + int(d.get("expires_in", 3600))
        return self._token

    def _call(self, method, url, body=None):
        req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, method=method,
                                     headers={"Authorization": "Bearer " + self.token(),
                                              "Content-Type": "application/json"})
        _, raw = self.transport(req)
        return json.loads(raw) if raw else {}

    # ------------------------------------------------------------ mail
    def new_mail(self, after, limit=MAX_PER_WAKE):
        """Mail that arrived after `after` (unix seconds), oldest first."""
        q = {"structuredQuery": {
            "from": [{"collectionId": "mail"}],
            "where": {"fieldFilter": {"field": {"fieldPath": "at"}, "op": "GREATER_THAN",
                                      "value": {"timestampValue": ts(after)}}},
            "orderBy": [{"field": {"fieldPath": "at"}, "direction": "ASCENDING"}],
            "limit": int(limit)}}
        rows = self._call("POST", (API % self.project) + ":runQuery", q)
        out = []
        for r in rows if isinstance(rows, list) else []:
            doc = r.get("document")
            if not doc:
                continue
            d = _plain(doc.get("fields"))
            d["name"] = doc["name"]
            d["id"] = doc["name"].rsplit("/", 1)[-1]
            out.append(d)
        return out

    def answer(self, name, reply):
        """Write his reply onto a mail item (the sender reads it by the item's id)."""
        text = json.dumps(reply)[:REPLY_MAX]
        url = "https://firestore.googleapis.com/v1/" + name + "?updateMask.fieldPaths=reply&updateMask.fieldPaths=done"
        self._call("PATCH", url, {"fields": {"reply": {"stringValue": text}, "done": {"booleanValue": True}}})

    def tidy(self, before, limit=100):
        """Delete answered mail older than `before`. Returns how many went."""
        q = {"structuredQuery": {
            "from": [{"collectionId": "mail"}],
            "where": {"fieldFilter": {"field": {"fieldPath": "at"}, "op": "LESS_THAN",
                                      "value": {"timestampValue": ts(before)}}},
            "limit": int(limit)}}
        rows = self._call("POST", (API % self.project) + ":runQuery", q)
        n = 0
        for r in rows if isinstance(rows, list) else []:
            doc = r.get("document")
            if doc and _plain(doc.get("fields")).get("done"):
                self._call("DELETE", "https://firestore.googleapis.com/v1/" + doc["name"])
                n += 1
        return n


def to_items(mail):
    """Firestore mail -> the item shape robot/live.py replays."""
    out = []
    for m in mail:
        raw = m.get("raw") or ""
        try:
            body = json.loads(raw) if len(raw) <= 2000 else None
        except ValueError:
            body = None
        out.append({"id": m.get("id"), "name": m.get("name"), "path": m.get("path"), "body": body,
                    "raw": raw, "from": m.get("from"), "at": m.get("at"), "sig": m.get("sig")})
    return out
