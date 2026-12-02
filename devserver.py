#!/usr/bin/env python3
"""Development server with FAKE research (no network), for testing the page.

    BOZO_DB=dev.db python3 devserver.py

Never use this for the real Bozo: use lostrobot.py.
"""
import os
import threading
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from robot import config  # noqa: E402
from robot.research import FakeResearcher  # noqa: E402
from robot.server import App, Handler  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402
from tests.fixtures import PAGES  # noqa: E402

app = App(os.environ.get("BOZO_DB", "dev.db"), researcher=FakeResearcher(PAGES))
Handler.app = app
app.tick()
threading.Thread(target=app.loop, daemon=True).start()
print("dev server (fake research) on http://localhost:%d  admin token: %s" % (config.PORT, app.admin_token))
ThreadingHTTPServer(("127.0.0.1", config.PORT), Handler).serve_forever()
