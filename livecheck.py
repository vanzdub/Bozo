#!/usr/bin/env python3
"""Check that live Wikipedia / Wikidata lookups work on this computer.

    python3 livecheck.py

Teaches a fresh, throw-away Bozo a few lessons using the REAL research code
(a temporary database, deleted afterwards; your robot.db is not touched) and
prints what he concluded. About 15-20 small requests to Wikipedia/Wikidata,
one at a time. Costs nothing.

    python3 livecheck.py --ai

Instead checks the optional Gemini key (GEMINI_API_KEY): one tiny request,
then prints which model answered, or why Google refused. Never prints the key.
"""
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from robot.engine import Robot  # noqa: E402
from robot.lessons import Teacher  # noqa: E402
from robot.llm import LLM  # noqa: E402
from robot.research import ResearchUnavailable, WikiResearcher  # noqa: E402


class LoggingResearcher(WikiResearcher):
    """Remembers why a lookup failed, so this check can say so."""
    errors = []

    def lookup(self, topic):
        try:
            return super().lookup(topic)
        except ResearchUnavailable as e:
            self.errors.append("%s: %s" % (topic, e.why))
            raise
from robot.store_sqlite import Store  # noqa: E402

LESSONS = [
    ("A dog is a mammal", "confirmed"),
    ("Paris is the capital of France", "confirmed"),
    ("Albert Einstein was born in 1879", "confirmed"),
    ("A dog is a horse", "contradicted"),
    ("Paris is a city in Germany", "contradicted"),
    ("The Beatles came from Liverpool", "confirmed or partly/unclear"),
]


def main():
    d = tempfile.mkdtemp()
    st = Store(os.path.join(d, "check.db"))
    now = time.time()
    r = Robot(st, llm=LLM(st, key=""), now=now)
    res_ = LoggingResearcher()
    t = Teacher(r, res_, None)
    ok = 0
    for i, (text, expect) in enumerate(LESSONS):
        res = t.teach(text, "", "check%d" % i, now + i)
        t.process_queue(now + i, 10)
        l = st.lesson(res["lesson_id"]) if res.get("lesson_id") else {"status": res["status"], "reply": res["reply"]}
        good = l["status"] in expect
        ok += good
        print("%-40s -> %-13s (expected %s) %s" % (text, l["status"], expect, "OK" if good else "<-- check"))
        print("    Bozo: %s" % l["reply"])
    print()
    if res_.errors:
        print("Some lookups failed:")
        for e in res_.errors:
            print("   ", e[:200])
        if any("CERTIFICATE_VERIFY_FAILED" in e for e in res_.errors):
            print("Python can't check Wikipedia's certificate. With the python.org Python on a Mac, open")
            print("Applications > Python 3.x and double-click 'Install Certificates.command' once.")
    print("%d of %d as expected." % (ok, len(LESSONS)))


def ai_check():
    from robot import config
    from robot.llm import LLMError
    if not config.GEMINI_API_KEY:
        print("No key found. In this Terminal window run:  export GEMINI_API_KEY=\"your-key\"")
        return
    d = tempfile.mkdtemp()
    llm = LLM(Store(os.path.join(d, "check.db")))
    print("Key found (%d characters). Asking Google, model %s..." % (len(config.GEMINI_API_KEY), llm.model))
    try:
        text = llm._http("Reply with exactly: hello from Mars", 20, 0.0)
        print("It works! Model %s said: %s" % (llm.model, " ".join(str(text).split())[:80]))
        print("Start Bozo from this same window so he gets the key: python3 lostrobot.py")
    except LLMError as e:
        from robot.llm import _HINTS
        print("Google said no: HTTP %s %s" % (e.code, _HINTS.get(e.code, "")))
        if e.message:
            print("   ", e.message)
    except Exception as e:
        print("Couldn't reach Google:", type(e).__name__, str(e)[:160])


if __name__ == "__main__":
    ai_check() if "--ai" in sys.argv else main()
