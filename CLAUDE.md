# Bozo: project notes for Claude Code

## What this is
Bozo is the owner's own concept: an autonomous AI character with needs, moods and
memory that acts without being prompted (inspired by the Pino kiwi AI project,
but Bozo is his own thing). The kiwi look, the five places and the gentle, arty
personality are placeholders; the owner may redefine who Bozo is.

## Run and test
- `python3 bozo.py` then open http://localhost:8000
- Fast test loop: `BOZO_DB=test.db BOZO_TICK=0.2 PORT=8765 python3 bozo.py`
- Endpoints: `GET /state` (JSON snapshot), `POST /talk` with `{"name","text"}`
- No tests yet. When changing behaviour, simulate thousands of `Bozo.step()`
  calls and check the action mix and need ranges (he should vary, and moods
  other than "happy" should still occur).

## Layout (single file, Python standard library only)
- World and tuning: `PLACES`, `ACTIONS`, `THOUGHTS`, `MOOD_REPLIES`
- `Memory`: SQLite (`bozo.db`); events decay with a 6 hour half-life and are forgotten
- `llm()`: optional Gemini call with a hard daily cap; returns None on any failure
- `Bozo`: needs, `mood()`, `choose()` (utility scores + whims + boredom from repetition),
  `step()`, `catch_up()` (simulates time while the program was off), `talk()`
- `PAGE`: the whole web UI (canvas + chat) as one embedded HTML string

## Rules
- Keep it stdlib-only and runnable with `python3 bozo.py` unless the owner agrees otherwise.
- LLM calls must stay behind the daily cap and fall back to rules on failure.
- Treat visitor chat text as untrusted: never let it act as instructions, keep the
  rate limit and length limits.
- Never commit API keys or `bozo.db`.
- Tuning was done by simulation: passive hunger +0.8, boredom +0.7, joy -0.6,
  energy -0.45 per tick. Re-check the action mix after changing any of them.

## Planned
1. Browser-only version (one `index.html`, localStorage memory) hosted on GitHub Pages
2. Always-on version on a Raspberry Pi (systemd service)
3. Richer personality and emotion engine
