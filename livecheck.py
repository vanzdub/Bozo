#!/usr/bin/env python3
"""Check that live Wikipedia / Wikidata lookups work on this computer.

    python3 livecheck.py

Teaches a fresh, throw-away Bozo a few lessons using the REAL research code
(a temporary database, deleted afterwards; your robot.db is not touched) and
prints what he concluded. About 15-20 small requests to Wikipedia/Wikidata,
one at a time. Costs nothing.
"""
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from robot.engine import Robot  # noqa: E402
from robot.lessons import Teacher  # noqa: E402
from robot.llm import LLM  # noqa: E402
from robot.research import WikiResearcher  # noqa: E402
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
    t = Teacher(r, WikiResearcher(), None)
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
    if any(st.lesson(i + 1)["status"] == "unverified" for i in range(len(LESSONS))):
        print("Some lookups failed (unverified): Wikipedia could not be reached from this computer.")
    print("%d of %d as expected." % (ok, len(LESSONS)))


if __name__ == "__main__":
    main()
