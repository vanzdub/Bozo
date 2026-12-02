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

Planning. See [docs/DESIGN.md](docs/DESIGN.md) for the design, phases and open
questions. Phase 1 (a local-first version that runs free on a Mac) has not been
built yet.

## Legacy prototype

`bozo.py` is the earlier kiwi / Town Artist prototype. It still runs:

```
python3 bozo.py
```

Then open http://localhost:8000. Python 3 only, no installs. An optional
free-tier Gemini key (`GEMINI_API_KEY`) lets it write thoughts with an LLM;
without one it runs on rules. Never commit your key.
