#!/usr/bin/env python3
"""List the robot/ modules the website loads into the browser (web/browser/files.json).

    python3 tools/site_files.py

Run it after adding or removing a file in robot/. tests/test_browser.py checks the list is current.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "web", "browser", "files.json")
SKIP = {"store_firestore.py"}


def robot_files():
    return sorted(f for f in os.listdir(os.path.join(ROOT, "robot")) if f.endswith(".py") and f not in SKIP)


def main():
    with open(OUT, "w") as f:
        json.dump({"files": robot_files()}, f, indent=1)
        f.write("\n")
    print("wrote", os.path.relpath(OUT, ROOT))


if __name__ == "__main__":
    main()
