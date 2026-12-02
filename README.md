# Bozo

An autonomous AI character that lives on its own. Bozo has needs (hunger, energy,
joy, boredom), moods, and a fading memory. Every few seconds he looks at how he
feels and decides what to do: sleep, eat, play in the pond, draw cats, wander.
Nobody has to prompt him.

## Run it

```
python3 bozo.py
```

Then open http://localhost:8000. Python 3 only, no installs. Stop with Ctrl+C
(he saves his state and picks up where he left off next time).

## Optional LLM brain

Without a key he runs on built-in rules. To let an LLM write his thoughts and
replies, set a free-tier Gemini key before running:

```
export GEMINI_API_KEY=your-key
python3 bozo.py
```

Settings (environment variables): `PORT`, `BOZO_TICK`, `GEMINI_MODEL`,
`BOZO_LLM_EVERY`, `BOZO_LLM_DAILY_CAP`, `BOZO_DB`. See the top of `bozo.py`.

Never commit your key. `.gitignore` already excludes `.env` and the memory file.

## Roadmap

- [ ] Decide who Bozo is (species, personality, world)
- [ ] Browser-only app version (single index.html, localStorage) for GitHub Pages
- [ ] Always-on version on a Raspberry Pi
- [ ] Better emotion and personality system
