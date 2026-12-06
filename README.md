# Bozo the Lost Robot

Bozo is a lost, broken old entertainment robot, stranded on Mars and far from his
people on Earth. He knows nothing. Visitors teach him facts, words and ideas. He
looks them up, keeps what checks out as memories, gets confused by what doesn't,
and draws a picture of each thing he learns on a rack in his warehouse.

Nobody has to prompt him. He runs on the real clock with needs (battery,
curiosity, confusion, loneliness), moods and a memory that fades if he is
neglected. Someday, if enough people teach him enough new things, he might find
his way home. There is no ending.

> Bozo is a computer program: a rules engine plus memory, optionally helped by a
> language model for speech. He is not conscious, and the stranded-robot story
> is fiction.

## Status

Phase 1 (local, free, on your own computer) is built. See
[docs/DESIGN.md](docs/DESIGN.md) for the design and
[docs/SIMULATION.md](docs/SIMULATION.md) for the long-run simulation report.

## Run him on your Mac

Python 3.9 or newer, nothing to install:

```
cd Bozo
python3 lostrobot.py
```

Open http://localhost:8000. The terminal prints an **admin token**; open
http://localhost:8000/admin (only works from the same computer) and paste it to
review, hide, wipe or re-judge memories, ban a visitor, grant his wants (each becomes an object in his world), tell him
news, and back up or restore. http://localhost:8000/mind shows what's on his
mind: why he's doing what he does, what he's unsure of, wants, feels and keeps.
Stop with Ctrl+C. When you start him again he catches up on the time he was off.

Files he creates (never commit them): `robot.db` (his memory), `backups/`
(automatic copies every 6 hours and nightly, kept 14 days), `.bozo_salt`.

Optional AI check: `export GEMINI_API_KEY=...` before starting. It is used only
to judge facts the rules can't settle, the odd thought, and to choose between the
moves his rules allow (the rules still decide if anything goes wrong), capped at
`BOZO_LLM_DAILY_CAP` calls a day (default 200). Without a key he runs on rules.

Mars time: by default his day and night follow your computer's clock. To live
on real Mars sols instead (24 h 39 min 35 s), start him with
`BOZO_DAY=mars python3 lostrobot.py`.

## The website (GitHub Pages, no server)

The same Bozo also runs as a plain website: no server, nothing to install. The
page loads his Python brain (this very `robot/` folder) into the browser with
[Pyodide](https://pyodide.org) (Python compiled for the web, free and open
source, loaded from the jsDelivr CDN: about 15 MB the first time, cached after).
He runs in a background worker, saves his memory in the browser's own storage
(IndexedDB) and catches up on the time the page was closed, just like the Mac
version catches up after the computer was off.

- **One Bozo per browser.** Each phone or computer has its own Bozo. The admin
  page can export his memory file and import it on another device.
- **Password lock.** Every page asks for the site password first. Only a salted
  PBKDF2 hash is stored (`web/browser/lock.js`). Change it with
  `python3 tools/set_password.py`, then commit and push. This only keeps casual
  visitors out: the site is static files, so anyone who can read them can get
  past it.
- **Admin page** (`web/admin.html`, linked from the main page): overview, the
  optional Gemini key and daily cap (kept only in that browser, sent only to
  Google), export / import / start over, creator, wants, memories, lessons and
  his event log.
- Research goes from the browser straight to Wikipedia and Wikidata (the same
  fixed addresses as on the Mac). Nothing else is sent anywhere.

To publish: GitHub repository Settings, Pages, "Deploy from a branch", branch
`main`, folder `/ (root)`. The site appears at `https://<user>.github.io/Bozo/`.
`index.html` at the top of the repo forwards to `web/index.html`, and `.nojekyll`
makes GitHub serve `robot/__init__.py` too. After adding a file to `robot/`, run
`python3 tools/site_files.py` (a test checks it).

## Tests and simulation

```
python3 -m unittest discover tests
python3 sim.py --days 60 --visitors 15
python3 sim.py --days 30 --scenario bots
python3 sim.py --days 90 --ai      # a careless fake AI chooses his moves
```

`python3 livecheck.py` checks that live Wikipedia/Wikidata lookups work on your
computer (a throw-away database; about 20 small requests).

`devserver.py` runs the page with fake research (no network), for trying the UI.

The 3D world uses three.js (MIT licence), saved in `web/vendor/` so nothing needs installing.

### Bozo's 3D body

Bozo's body in the 3D world is `web/models/bozo.glb`, built by a Blender script
from plain shapes (no images). To rebuild it, and watch him take shape piece by
piece in the Blender window:

```
/Applications/Blender.app/Contents/MacOS/Blender --factory-startup --python tools/bozo_model.py -- web/models/bozo.glb --watch
```

Leave out `--watch` and add `--background` to build it in a few seconds without a window.
If the model is missing or fails to load, the page shows the old block robot.
`?model=off` on the page shows the block robot; `?model=name` loads
`web/models/name.glb` instead, so another model (for example one from Meshy) can be
dropped into `web/models/` and tried without code changes. A model with nodes named
`Head`, `Arm_R`, `Arm_L`, `Eye_R`, `Eye_L`, `Bulb` and `Chest` gets the full
animation; any other model is sized to his height and moves as one piece.

The Tim Bolts coffee kiosk is modelled the same way: `web/models/kiosk.glb` (about
180 KB, one mesh per material) from `tools/kiosk_model.py`. Watch it being built with

```
/Applications/Blender.app/Contents/MacOS/Blender --factory-startup --python tools/kiosk_model.py -- web/models/kiosk.glb --watch
```

The sign, menu board, open light, serving arm and his steaming cup are still drawn by
the page, so they keep working; if the model is missing (or with `?model=off`) the
page shows the old block kiosk.

## Legacy prototype

`bozo.py` is the earlier kiwi / Town Artist prototype. It still runs:

```
python3 bozo.py
```

Then open http://localhost:8000. Python 3 only, no installs. An optional
free-tier Gemini key (`GEMINI_API_KEY`) lets it write thoughts with an LLM;
without one it runs on rules. Never commit your key.
