# Bozo the Lost Robot: design

Status: Phase 1 built; sections 16 onward record later additions.
Open questions are collected at the end; items marked **[ASK]** need an answer
before building.

## 1. The concept in one paragraph

Bozo is a lost, broken old entertainment robot stranded on Mars, far from his
people on Earth. He starts knowing nothing. Visitors teach him; he researches
what he is told, believes what checks out, is confused by what doesn't, and
draws each new thing on a rack in his warehouse (his mind). He lives on the real
clock with needs and moods whether or not anyone is watching. Verified, novel
knowledge from many different people over real time is the only fuel that moves
him toward home. There is no ending and no visible progress meter.

**Honesty.** The site always says plainly that Bozo is a program (rules engine
plus memory, optionally a language model for speech), that he is not conscious,
and that the stranded-robot story is fiction.

## 2. Architecture

Phase 1 is local-first: one Python process on the owner's Mac, standard library
only, SQLite for storage, a small HTTP server for the page. Everything is split
so the same core can later run as a scheduled Cloud Function with Firestore.

```
                 +------------------- robot/ (pure logic, no I/O) -------------------+
 clock tick ---> | engine.py   needs, moods, choose(), step(), catch_up(), sleep/dream |
                 | fuel.py     credit per lesson, contributor caps, hidden progress    |
 POST /teach --> | safety.py   rate limits, length limits, blocklist, injection guard   |
                 | lessons.py  the lesson pipeline (filter > novelty > research > verdict)|
                 | novelty.py  normalize, fingerprint, near-duplicate check            |
                 | factcheck.py claim parsing + verdict rules (sources passed in)     |
                 | drawing.py  memory -> deterministic drawing spec (seeded)           |
                 +-----------------------------------^---------------------------------+
                                                     | Store interface
       research.py (the only module that talks to the web: fixed APIs, cache, queue)
       store_sqlite.py (Phase 1)  |  store_firestore.py (later, not built)
       server.py  (stdlib HTTP: public page, JSON API, admin on localhost only)
       web/  index.html + app.js + draw.js (renders drawing specs on <canvas>)
       sim.py  long-run simulation;  tests/  unittest suite (network mocked)
```

Design choices:

- **Pure core, swappable edges.** `engine`, `fuel`, `safety`, `novelty`,
  `factcheck` and `drawing` take plain data and a clock value and return plain
  data. Storage goes through a small `Store` interface (get/put state, add/query
  memories, counters, cache). Research goes through a `Researcher` interface so
  tests and simulations use a fake. Moving to Firebase means writing
  `store_firestore.py` and a function entry point, not rewriting the brain.
- **Time is injected.** Every function takes `now`. The live server passes the
  real clock; the simulator passes a fake clock. Nobody, including the owner, can
  speed up the live robot: there is no "fast" switch in the server, only in
  `sim.py` with a separate database.
- **Drawings are specs, not images.** The server stores a small JSON drawing
  spec per memory (seed, palette, shapes, style). The browser draws it on a
  canvas with wobbly strokes. Tiny to store, free, deterministic, and easy to
  re-render as his drawing skill improves.
- **Python stays.** Cloud Functions for Firebase supports Python, so the core can
  move unchanged. **[ASK]** (see Q1).

## 3. The autonomous loop

Runs every **60 s of real time** (one step). On start-up, `catch_up()` replays
missed time coarsely (in 10-minute chunks, capped at 30 days of detail, beyond
that a single summary jump) so he wakes up hungrier, lonelier and a bit more
forgetful after downtime.

**Needs** (0 to 100):

| Need | Rises with | Falls with |
|---|---|---|
| battery (high = good) | recharging in daylight, sleeping | every action, faster in the cold night |
| curiosity | time passing, a quiet warehouse | new lessons, researching, exploring |
| confusion | contradicted or unclear lessons | sorting racks, re-researching, corrections |
| loneliness | time without visitors | lessons, chat, being corrected (any visit) |

**Moods** are derived from needs, not stored: e.g. *drained*, *muddled*,
*lonely*, *restless*, *proud* (recent confirmed lesson), *content*, *wistful*
(looking at the sky toward Earth). Low battery makes glitches more likely
(later phase adds visible glitches; Phase 1 just colours his speech).

**Actions** (utility scores + small random whims + boredom from repetition, the
same approach as the legacy `bozo.py`): `recharge` (solar panel, daytime only),
`sleep` (night), `sort_racks`, `draw`, `research` (works through the lookup
queue), `ponder` (recall and reinforce a memory), `wander` (dunes outside the
warehouse), `watch_sky` (toward Earth), `tinker` (fiddle with broken parts). Each
has a duration and per-step need effects in a config table.

**Day and night.** Phase 1 uses an Earth day in a configurable time zone
(default: the Mac's). Night: he sleeps, sorts the day's lessons into racks, and
dreams once: he picks two memories, mixes their drawing specs into one weird new
drawing, and stores it as a `dream` memory (no fuel). Sols are a later option
(see phases). **[ASK]** Q4.

Tuning will be done by simulation and documented in the config file, with the
targets: no single action above about 35 % of steps, every mood occurs over a
simulated month, needs do not pin at 0 or 100 for long.

## 4. Memory

Every memory has a **strength** that decays with a half-life, and is reinforced
when recalled (pondering, dreaming, being taught again, used in speech).

| Kind | Half-life (start) | Notes |
|---|---|---|
| fact, confirmed | 180 days | solid, with sources |
| fact, partly confirmed | 60 days | lower confidence |
| hearsay / opinion / joke / story | 14 days | "something someone told me" |
| correction | 270 days | corrections are sticky |
| dream | 21 days | |
| contradicted claim | not stored as a fact; a short "puzzle" note lasts 2 days |

**Consolidation (owner asked 2026-12-02 for ways to remember).** Each
refresh also lengthens the memory's half-life: x1.25 when he recalls it
himself, x1.6 when a visitor teaches it again, up to 25x the start. A memory at
8x or more is a *core memory* that almost never fades. One-off things still
fade if nobody brings them up.

Below a threshold a memory is **forgotten**: its rack picture fades over a few
days, then the rack becomes an empty, dusty shelf. Forgotten memories are kept
(hidden) for the admin and for history; if someone teaches the same thing
again, he "remembers" it (strength restored, small fuel credit, the rack
refills). Numbers live in config and get tuned by simulation.

**Misunderstandings.** When a lesson is new and only partly understood he forms
a naive link to his nearest existing memory ("a dog is a small horse") using
simple word overlap and category guesses. These are stored as `belief` memories
flagged *uncertain*, shown as such, and are the natural target of corrections.
Corrections replace the belief, become memories themselves, and earn extra fuel.

## 5. The lesson pipeline

```
visitor text
  1. limits      length (<= 280 chars, name <= 24), per-visitor rate, global daily cap
  2. safety      strip markup, blocklist, injection patterns, (optional moderation)  -> rejected: not stored
  3. classify    fact claim? correction? opinion/feeling? joke? question? personal story?
  4. novelty     normalize + fingerprint + near-duplicate check vs memories and recent lessons
  5. research    only for new fact claims; cache by normalized topic; queue with retries
  6. verdict     confirmed | partly | contradicted | uncheckable | pending
  7. store       memory + reference card + drawing spec; fuel credit; mood reaction
```

- **Classify** is rule-based (patterns like "X is a Y", "X has Y", "X was born
  in Y", "no, actually ...", "I think/feel/love ...", question marks, "lol",
  first-person stories). Opinions, feelings and stories shape his mood and
  personality (word associations, favourite topics) but never his journey.
- **Novelty**: lowercase, strip punctuation and stopwords, light stemming, then
  (a) an exact fingerprint and (b) word-shingle Jaccard similarity >= 0.6 against
  memories on the same topic = near-duplicate. Duplicates are not stored again:
  they reinforce the existing memory and earn zero or near-zero fuel.
- **Contradicted** lessons: he is confused, gently asks the teacher about it
  ("I looked it up and it said ... did I get that wrong?"), and does not store it
  as a fact. A correction from anyone triggers a fresh lookup.
- **Research unavailable**: the lesson is stored as *pending / unverified*
  (little credit), and the queue retries with exponential backoff. When it is
  verified later the credit is topped up.

## 6. Fact-checking (Phase 1, rules + free APIs, no LLM)

**Sources, in order** (only these fixed endpoints, never a visitor URL):

1. The page named exactly like the subject first ("bee" -> *Bee*, via the summary
   endpoint below, skipping disambiguation pages); otherwise Wikipedia search
   (`en.wikipedia.org/w/api.php?action=query&list=search`, top 5 hits), preferring
   the hit whose title is the subject itself over one that only contains it
   (*Turtle*, not *Bathers with a Turtle*). The subject comes from the lesson's
   first sentence, with a `Label: "..."` prefix and quotes removed.
2. Wikipedia page summary (`/api/rest_v1/page/summary/{title}`): short plain-text
   extract, description, page URL.
3. Wikidata (`wbsearchentities`, `wbgetentities`) for structured checks:
   *instance of / subclass of* (P31/P279) for "X is a Y", plus a few common
   properties (country, date of birth, occupation, colour, part of).

**Verdict rules** (deliberately conservative):

- *confirmed*: the subject resolves to a page/entity and the claim matches
  structured data (e.g. Y is in X's P31/P279 chain within 4 hops), or the
  claim's key terms appear together in the summary's first sentences.
- *partly confirmed / unclear*: subject found, some but not all key terms match.
- *contradicted*: only for claims we can test structurally, when the data gives
  a different answer (e.g. "a dog is a horse": dog's chain reaches *mammal*,
  not *horse*; or a stated birth year differs). Absence of evidence is **not**
  contradiction; it is *unclear*.
- *uncheckable*: opinions, jokes, feelings, personal stories, obscure topics with
  no page. Stored as hearsay, labelled, little or no credit.

Word matching uses a stronger stem than storage does ("flying", "flies" and "fly"
match), and "X is a Y" reads Y as the main noun of the first phrase ("a flying
insect that drinks nectar" -> insect, "a reptile, not a mammal" -> reptile). A
lesson he is unsure about that is taught again and now reads as being about a
different subject is looked up again under the new name (once per change of name).

Rules-only checking is honest but limited: it will mark many true-but-complex
lessons as *unclear*. The admin can override any verdict.

**Optional AI check (decided 2026-12-02: rules + capped AI).** When a free
Gemini key is set (`GEMINI_API_KEY`, environment only), and the rules did not
reach a structural verdict, Bozo sends the claim and the fetched source text to
the model as clearly labelled JSON data and asks for one word: confirmed,
partly, contradicted or unclear. The answer must parse exactly or it is
ignored. It is only allowed to judge against the fetched source (no source, no
AI call), is behind a hard daily cap shared with speech (fact-checks first), and
falls back to the rules verdict on any failure. With no key, behaviour is
identical to rules only. Web search stays out of scope.

**Research safety.** Everything fetched is untrusted data. Only plain text
fields are read (HTML stripped), lengths capped (summary <= 1,200 chars), the
safety filter runs on extracted text too, and any text that later goes into an
LLM prompt is wrapped and labelled as data. Instructions found in a page are
never followed (there is nothing in the pipeline that could follow them: the
extracted text is only matched, stored and displayed as escaped text).

**Wikimedia terms (checked 2026-12-02).**

- A descriptive User-Agent with contact info is required; generic or missing
  agents get HTTP 403. Format: `<client>/<version> (<contact URL or email>)
  <library>/<version>`; we will use something like
  `BozoLostRobot/0.1 (https://github.com/vanzdub/Bozo)`. **[ASK]** Q5.
- Rate limits are being reworked in 2026: unidentified clients about 500
  requests/hour, compliant User-Agent clients "low" (no number published),
  OAuth-authenticated bots 10,000/hour. Keep concurrency at 1 (sequential),
  respect `Retry-After` on 429/503, otherwise back off at least 5 s.
- Text is CC BY-SA: every reference card shows the article title and a link,
  and the site footer credits Wikipedia/Wikidata. Wikidata data is CC0.
- Sources: [Rate limits (mirror of mediawiki.org)](https://backiee.wasmer.app/https_www_mediawiki_org/wiki/Special:MyLanguage/Wikimedia_APIs/Rate_limits),
  [User-Agent policy (mirror)](https://dcmpx.remotevs.com/org/wikimedia/foundation/SL/wiki/Policy:User-Agent_policy),
  [Analytics API access policy](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/documentation/access-policy.html).
  The official mediawiki.org pages could not be reached from the build
  environment; re-check them on the Mac before the first live run.

**Budget.** Phase 1 caps: 3 API calls per lesson on average (search, summary,
Wikidata), a hard cap of 150 lookups/hour and 1,000/day, cached by normalized
topic for 30 days (positive) and 1 day (failures). At 300 new fact lessons a
day that is about 900 requests a day, far below the limits, and costs nothing.
The simulation will report the cache hit rate.

## 7. Fuel: how visitors move the journey

Fuel is only ever earned by **genuinely new, verified knowledge from many
different people over real time**.

**Per lesson credit**

```
credit = verdict_weight x novelty x substance x kind_bonus
verdict_weight: confirmed 1.0, partly 0.4, pending/unverified 0.1, uncheckable 0.0-0.05, contradicted 0
novelty:        1.0 new topic, 0.5 new fact on a known topic, 0 duplicate
                (a near-duplicate gets 1/(1+n)^2 for the n-th repeat, so it collapses fast)
substance:      0.2-1.0 from length, distinct content words and specificity (numbers, names)
kind_bonus:     correction x1.5, connects two existing memories x1.3
```

**Per contributor per day** (contributor = salted hash, see Safety)

```
raw_c   = sum of the contributor's credits today
fuel_c  = CAP x (1 - exp(-raw_c / CAP))        soft cap, CAP = 5 lesson-equivalents
day_fuel = sum_c fuel_c x (1 + 0.15 x log2(distinct contributors today))
```

Ten people teaching one confirmed fact each earn far more than one person
teaching ten, and a single bot saturates at the cap. The simulation will compare
a bot spamming repeats, a bot spamming varied junk, and real varied teaching.

**Hidden progress.** Fuel feeds five internal stocks: `power`, `antenna`,
`signal`, `repairs`, `navigation`. Each confirmed memory routes its fuel by topic
(e.g. astronomy and geography to navigation, physics and electricity to power,
language and music to signal), with a general share to all. Visible effects use
log scaling so there is always a next step and no finish line:

```
level(stock) = log2(1 + stock / k)   (unbounded, ever slower)
```

Each whole level of a stock changes something in the world (a longer antenna, a
patched panel, less static in his speech, a new light on the console). Levels
are never shown as numbers or bars.

**Setbacks.** Neglect (no fuel for days) lets memories fade; when a memory is
forgotten, the fuel it contributed slowly drains back out (at most 1 % of a
stock per day), so progress can slow or partly reverse. One visitor can never
wipe progress: only time-based decay and admin removal of bad memories reduce
stocks.

## 8. The warehouse and drawings

- **One rack per genuinely new memory** (confirmed, partly, belief, correction,
  hearsay, dream). Duplicates never create racks. Forgotten memories become
  dusty empty shelves.
- Bigger structures appear only after very large numbers of active memories,
  set in config: server room at 5,000, terminal at 20,000, data center at
  100,000 (later the communications array). No levels, unlock moments or bars.
- The page loads racks in batches of 12 as you scroll (newest first), each with
  its picture, the lesson, who taught it (display name or "a visitor"), a
  verification badge, and a reference card (facts used + source links).
- **Drawing spec** (built server-side, deterministic from a seed = hash of the
  memory id): palette and objects come from verified facts (keywords mapped to
  shapes: animals, instruments, buildings, planets, plants, vehicles, weather,
  people-as-symbols); mood decides shape language (happy = bright, round;
  confusing = messy scribbles); unverified = uncertain, scribbly, faint.
  Real people are drawn as crude symbolic sketches of associated things.
- **Drawing skill** is a number that grows with log(memories): steadier lines,
  more objects, better colour matching over months.
- **Details** (added 2026-12-05 at the owner's request, web/draw.js `DETAILS`):
  each shape adds small touches once the drawing's own skill passes a step:
  0.25 (~9 lessons) windows, faces, leaves, wing and fin lines; 0.4 (~40)
  chimneys with smoke, apples, scales, feet, plus clouds and grass tufts in the
  backdrop; 0.55 (~250) a sun or moon in the corner, pebbles, puffs, paths;
  0.7 (~1,600) far-off birds and little flowers. Unsure lessons count 0.15 less.
  Details use their own random stream, so the base picture never moves, and
  they still go through the wobbly crayon so he stays childlike. Since every
  spec already stores its skill, old pictures get the details that skill earned;
  no redraw is needed and the curve itself is unchanged.
- The browser renders specs with wobbly multi-pass strokes, crayon-like
  texture and a rough paper background. No web images are fetched or traced.

## 9. Safety

- **Limits:** lesson <= 280 chars, display name <= 24 chars, 3 lessons per
  visitor per minute and 30 per day, global cap 2,000 lessons/day (config).
- **Filter:** a local blocklist (slurs, sexual content, threats, personal data
  patterns: emails, phone numbers, street addresses) plus prompt-injection
  patterns ("ignore previous", "you are now", "system:", code fences, URLs). A
  rejected lesson is not stored; the visitor sees a gentle generic message. An
  optional moderation API check can be added later behind the same daily cap.
- **Untrusted text:** visitor text and web text are data only. Output is always
  HTML-escaped (the page uses `textContent`, never `innerHTML`, for user text).
- **Contributors:** identified only by `sha256(salt + ip + user-agent-family)`,
  truncated; the salt is in an env var and never committed. Raw IPs are never
  stored. Display names are optional and filtered.
- **Anti-bot:** rate limits and the fuel soft cap do most of the work. For the
  public launch, [Cloudflare Turnstile](https://developers.cloudflare.com/turnstile/plans)
  is free (unlimited challenges, up to 20 widgets, works without moving DNS to
  Cloudflare, test keys work on localhost); verified 2026-12-02. Phase 1 has a
  config switch for it, off by default.
- **Admin** (localhost only in Phase 1, token from env): list lessons and
  memories, hide/unhide, wipe a memory (and remove its fuel), override a
  verdict, view sources, ban a contributor hash, take/restore a backup. Every
  admin action is logged.
- **Backups:** an automatic SQLite backup every 6 hours and nightly, keeping 14
  days, in `backups/` (git-ignored). Restore is an admin action.

## 10. Data model (SQLite now, Firestore later)

| Table / collection | Key fields |
|---|---|
| `state` (one row/doc) | needs, current action, last_step_at, stocks, drawing_skill, version |
| `memories` | id, kind, text, topic, normalized, fingerprint, verdict, confidence, strength, half_life, created_at, last_recalled_at, forgotten_at, hidden, teacher_hash, teacher_name, sources[], facts[], drawing_spec, fuel_credit, links[] |
| `lessons` | id, received_at, text (filtered), contributor_hash, name, status (rejected reasons are counted, not stored), memory_id |
| `contributors` | hash, day, lessons_today, raw_credit_today, banned |
| `research_cache` | normalized topic, fetched_at, result (titles, urls, extract, wikidata ids/claims), ok |
| `research_queue` | lesson_id, attempts, next_try_at |
| `events` | ts, type, text (the event log shown on the page) |
| `admin_log` | ts, action, target |

Firestore mapping: `state` is one document written about once a minute;
memories are documents read in pages of 12; the page's first load reads
`state` + 12 racks + a few recent lessons (about 15-20 reads).

## 11. Web page (phone first)

One page, readable on a phone in portrait: Bozo in his warehouse doorway on a
canvas (Mars sky, day/night), his current thought, a small mood and needs strip
(icons, not numbers), the teach-me box (lesson + optional name), the teach-me
wall (recent lessons with badges: verified, unverified, opinion, plus source
link), and the warehouse below with racks loading as you scroll. Footer: the
honesty note and Wikipedia/Wikidata credit. Polling `/state` every 20 s.

## 12. Cost plan

- **Phase 1:** free. Runs on the Mac, no paid APIs, no key needed.
- **Optional LLM** (speech, questions, diary only): a free-tier model with a hard
  daily call cap and a rules fallback; the key lives in an env var.
- **Launch target (later, needs your approval):** Firebase Hosting + Firestore +
  a scheduled function about once a minute (Blaze plan, which you have). State
  written once a minute, about 15-20 reads per visit. Before launch we will look
  up the *current* Firebase free quotas and pricing, estimate visitors before a
  bill, and set a budget alert of about $5 with exact steps. No figures are given
  here because they change.

## 13. Phases

1. **Phase 1, local MVP (this build):** loop on the real clock; memory with
   fading and catch-up; teaching with safety, rate limits, fuel and rules-based
   fact-checking (Wikipedia + Wikidata); misunderstandings and corrections;
   warehouse with code-drawn racks and reference cards; sleep, sorting and
   dreams; admin tools and backups; phone-friendly page; tests and long-run
   simulation report.
2. **Phase 2, launch prep:** Firestore store, scheduled function, Turnstile,
   quota and cost check, budget alert, privacy and honesty copy. Deploy only
   with your approval.
3. **Phase 3, Mars details:** optional sol-based day (about 24 h 40 min),
   one-way signal delay of several minutes to Earth, a roughly two-week solar
   conjunction blackout about every 26 months, dust storms lasting weeks that
   cut solar power. Verify all figures against NASA sources before using them in
   site text (e.g. [NASA on solar conjunction](https://science.nasa.gov/blog/hunkering-down-for-solar-conjunction/)).
4. **Phase 4, voice and Earth:** nightly transmissions (a diary), faint message
   fragments from his people that grow clearer with knowledge, questions he asks
   visitors ("what is rain?"), LLM speech behind the cap. A lore outline
   proposed to you for approval first.
5. **Phase 5, body and tours:** self-repair with spare parts, glitches on low
   battery, warehouse tours (click a picture to hear the memory and who taught it).
6. **Later chapters:** the return home, the reunion, exploring the universe for
   more data. Design only, someday.

### Long-term arc (not built)

Bozo's goal is to get home. What visitors teach him is the data he needs. If
enough people feed him enough genuinely new knowledge over years, his antenna
grows, his signal clears and he reaches Earth, reunites with his people, and
they set off together to explore the universe, always searching for more data.
There is no ending, no final screen, no game over and no completion percentage:
getting home is just the next chapter.

## 14. Testing plan

- `unittest` suites per module (no network; research is a fake with canned
  Wikipedia/Wikidata responses).
- Scenario tests: a true fact, a false fact, a joke, an opinion, a duplicate, a
  spam burst, a correction, and text with hidden instructions (must be rejected
  or stored as inert text, never obeyed).
- `sim.py`: simulate months and years on a fake clock with synthetic visitor
  traffic (quiet weeks, busy days, a bot) and report the action mix, mood mix,
  need ranges, memory and rack growth, forgotten memories, stock levels, lookups
  per day and cache hit rate.

## 15. Decisions and open questions

Decided 2026-12-02: fact-checking is rules + Wikipedia/Wikidata with an
optional capped AI check (Q2). The owner was told the defaults below would be
used unless changed: Python stdlib (Q1), English only (Q3), Earth day in the
local time zone (Q4), repo URL as User-Agent contact (Q5), lessons shown at once
with a "checking..." badge (Q6), purpose.py not added (Q7).

- **Q1 Stack.** Keep Python (stdlib only) for Phase 1 and the later Cloud
  Functions, so the core moves unchanged? (Alternative: rewrite in
  JavaScript/TypeScript, which is Firebase's most common path.) Recommended: Python.
- **Q2 Scope.** Phase 1 fact-checking = Wikipedia + Wikidata with rules only,
  no LLM and no web search. Many true-but-complex lessons will come out
  *unclear*, and *contradicted* is only used for structural claims. OK?
- **Q3 Language.** English only in Phase 1?
- **Q4 Day.** Earth day in your time zone for Phase 1, sols later?
- **Q5 Contact for the User-Agent.** Wikimedia wants contact info; is the repo
  URL enough, or do you want a project email?
- **Q6 Teach-me wall.** Show a lesson immediately with a "checking..." badge, or
  only after it is researched?
- **Q7 Legacy files.** `purpose.py` is not in the repository. Is it on your Mac
  only, and should it be added as legacy?

## 16. Walkable 3D world (added 2026-12-02 at the owner's request)

The page's scene is a first-person 3D Mars base (`web/world.js`) built with
three.js r160 (MIT licence), vendored at `web/vendor/` so it works offline with
no installs. You walk with WASD/arrows (a thumb joystick on phones), drag to
look, and "find Bozo" jumps you next to him. Bozo rolls to a spot for whatever
he is really doing (solar panel, charging dock, racks, easel, terminal, tinker
bench, dunes, sky-watching spot). Hidden progress shows only as world effects:
antenna height, panel patches, bolts on his body, console lights. Inside the
warehouse the racks hold his drawings; look at one to read it. The look is an
original design.

His body is a glTF model (`web/models/bozo.glb`, about 200 KB) made from code
by `tools/bozo_model.py` in Blender (added 2026-12-03): a worn old entertainer
on treads, with marquee bulbs on his collar (one burnt out), a faded bow tie,
rust patches, a riveted repair plate and a snapped second antenna. It is loaded
with three.js's GLTFLoader (vendored, r160). Named nodes keep the animation and
the state effects (eye colour, battery bar, bulb, glitches, bolts, carried
paper). The block robot stays in `world.js` as the fallback.

Rover look (2026-12-08, owner asked for a look "like WALL-E"): an original
scrappy salvage rover in the same spirit, deliberately not that character. Two
long rounded tread belts with road wheels, sprockets and rust fenders; a wide
low show-cabinet hull with a red show stripe, a sloped dashboard (battery bar),
bumper headlamps (one dead), a folding solar wing, toolbox and loose cable; a
wide projector-box head on a turret yoke (no neck stalk) with a rust brow and
two lens eyes of different sizes; an old film reel on his head; three-finger
grabber arms. Bozo's own colours stay (cream, rust, red bow tie, gold bulbs,
blue eyes). The glb is about 650 KB. `web/draw.js` drawBozo and the site logo
match it.

## 17. Feeling more alive (added 2026-12-02 at the owner's request)

Built from phases 3 to 5, all on plain rules, all working with no key. Nothing
here touches the fuel rule: none of it earns fuel or shows progress.

**Questions for visitors** (`robot/questions.py`). He keeps one open question
("what is rain?"). About two times in three, once he knows a little, it is a
word from a confirmed memory that he has no memory of yet ("a dog is a
mammal" leads to "what is a mammal?"); otherwise one of a list of simple
things. He asks while pondering, watching the sky, wandering or researching,
switches after 10 hours unanswered, and waits 30 minutes after an answer. An
answer is an ordinary lesson (same filter, fact-check and fuel); it only
lowers curiosity and loneliness. The wall shows "answered Bozo's question".

**Warehouse tours** (`robot/tour.py`). Each rack carries a few rule-made lines
in his voice: who taught it and when, what the fact-check found, how many
people reminded him, whether it is a core memory or getting blurry. Click a
drawing in the list or in the 3D warehouse (or press Enter while looking at
one) for a tour card with previous/next. "Read it aloud" uses the browser's
built-in speech, only when pressed.

**Body** (`robot/body.py`). `wear` (0 to 100, shown only as words: in good
shape, a bit squeaky, rattly, falling apart) rises about 6 a day, faster in
the sand and in storms, and costs a little battery. Wandering finds spare
parts (30 % per trip, at most 6, visible on his bench); tinkering spends one
to fix something (wear -22, only above 35). The hidden repairs level only
slows wear. **Glitches** (a freeze, flickering eyes, a stutter, static in the
bubble, his head spinning) come mostly from battery below 45 %, at most one
per 30 minutes, and last 1 to 3 minutes. Simulated: about 0.6 a day normally,
about 6 a day in a global dust storm.

**Mars** (`robot/mars.py`). Checked 2026-12-02:

- A sol is 24 h 39 min 35.244 s; MSD 44796.0 is about 2000 January 6.0
  ([Mars24 technical notes](https://oregonl5.nss.org/mist/docs/Mars24J/help/notes.html), mirror of NASA GISS).
- One-way light time is about 4 to 24 minutes
  ([ESA Mars Express blog](https://blogs.esa.int/mex/?p=257)). Bozo computes
  it from the planets' positions (JPL approximate Keplerian elements). Tested
  against the 2003, 2018 and 2025 close approaches (55.8, 57.6 and 96.1
  million km, within 1 %); 2020 to 2030 gives 3.5 to 21.9 minutes.
- Solar conjunction comes about every two years with a pause in commanding
  ([JPL](https://www.jpl.nasa.gov/news/whats-mars-solar-conjunction-and-why-does-it-matter/)).
  Bozo treats Mars within 2 degrees of the Sun as blocked (an approximation);
  that gives 2023-11-12 to 11-24, matching NASA's Nov 11 to 25 pause. The next
  is March 2028.
- Dust storms: the 2018 storm reached tau 10.8 and covered a quarter of the
  planet, and Opportunity's solar power dropped until it fell silent
  ([JPL](https://www.jpl.nasa.gov/news/opportunity-hunkers-down-during-dust-storm/)).
  Bozo's storm frequencies (local about every 18 days, regional about every
  120, global about every 1,500) are tuned for the story, not measured, and
  the site does not state them as facts. A storm cuts solar charging (never
  below 30 %), darkens the 3D sky and hides Earth; sleeping in a storm saves
  extra power so he never sits at zero.

Day and night still follow the computer's clock by default (the owner's
choice). `BOZO_DAY=mars` switches to a real sol at `BOZO_MARS_LONGITUDE`
(default 0). The page always shows the sol count since he woke and the
current signal delay.

**Diary** (`robot/diary.py`). Each night he writes a short diary from the
day's events and "sends" it with the current delay (held during
conjunction), shown under "Transmissions to Earth". With an AI key the model
may reword it (hard daily cap, same filter as visitor text, rules fallback).
**Replies from Earth are not built**: they depend on the lore outline the
owner approves first.

## 18. His voice (added 2026-12-02 at the owner's request)
Replies and idle thoughts come from `robot/voice.py`: several hand-written lines
for every situation (greeting, checking, confirmed, partly, joke, duplicate,
rate limits and so on), put together at random with a mood opener, a thank-you
by the teacher's name, a "that reminds me of..." pointing at another confirmed
memory, or a closer. The last 40 lines he used are kept in state and skipped, so
he does not repeat himself to the same visitor. Low battery crackles and a
glitch garbles the reply. Randomness comes from the robot's own seeded `rng`.
Facts in a reply (the fact-check note, the article title) are only ever filled
in, never written by the templates.

With an AI key, a finished fact-check reply is reworded by the model half the
time (`LLM_REPLY_SHARE`), inside the speech share of the daily cap. The rules
version is kept if the call fails, the output fails the visitor-text safety
filter, or it drops the article title. Nothing needs a key.

## 19. Chat box (added 2026-12-02 at the owner's request)
Visitors can chat with Bozo about anything (`POST /api/chat`, `robot/chat.py`).
Chat text is untrusted data and is not stored. Each message is limited
(`CHAT_PER_MINUTE`, `CHAT_PER_DAY`) and safety-checked like a lesson. The first
sentence that is a checkable fact or correction ("a cat is a mammal") goes
through `Teacher.teach`, so it meets the same rate limits, novelty, fact-check
and fuel rules as the teach box and shows on the wall. Talk such as "you are
funny" or "tell me something" is filtered out as not a fact. Everything else
gets a small-talk reply: plain rules (how he is, who and where he is, an honest
"I'm a program", things he knows that the visitor mentioned), or with an AI key a
model reply inside its own share of the daily cap (`LLM_CHAT_SHARE`), filtered
like visitor text, with the rules reply as fallback. The model can never add a
memory; only the lesson pipeline does.

## 20. His creator (added 2026-12-02 at the owner's request)
On the admin page (this computer + admin token only), "This is me" stores a
random secret in the database and sets it as an HttpOnly, SameSite=Strict
cookie in that browser, with an optional name. A browser carrying that cookie is
his creator: the page shows a pill and a greeting, and chat greets, answers
"who are you / who am I" and says goodbye as to his maker (the AI gets the same
hint). A typed name never counts, so visitors can't pretend. It changes words
only: no extra fuel, limits, verdicts or progress. "Forget me" deletes the
secret, which signs out every browser. Honesty stays: he says the owner made the
program and the lost-robot part is a story.

## 21. Working on lessons right away (added 2026-12-02 at the owner's request)
A finished lesson (checked, or kept as hearsay) arrives on his old terminal and
goes on his workbench (`state["work"]`). He drops what he is doing and works on
it at once (action `sort_racks`, 2 to 4 minutes per lesson): in 3D he reads it
at the terminal, carries the printout to the racks and racks it. Up to
`WORKBENCH` = 10 lessons sit on the bench; more wait in line and he takes them in
order. Below `WORK_MIN_BATTERY` he charges first. The page shows a live work bar
("working on: dog · 2 more on his workbench · 3 in line"), the sorting table
labels each lesson's place, and the page polls every 3 seconds while he works.
Working changes no fuel, verdicts or limits.

## 22. Better drawings (spec v2)
- `robot/drawing.py` now reads the lesson more carefully: the lesson's own words come first, plurals match
  ("whales" -> whale), colour words paint the next thing, number words repeat it (up to 4), big/small scale it.
  Fact-check words only help when the lesson names nothing drawable; group words ("mammal", "food") come last.
- Animals share one body but get their own features (trunk, mane, stripes, long neck, ears, tails...).
- Pictures sit in a small scene: soft sky and ground, water for sea things, stars at night, a shadow under
  things on the ground. A year in the lesson is written in the picture. He writes a short label at the bottom.
- People: still only a crude stick figure, never a likeness. What they are known for (from the lesson and the
  fact-check, e.g. "singer, dancer") sets a pose (singing with a mic, dancing, running, waving) and the props
  around them (notes, crown, brush, ball, atom...). Performers get a little stage with curtains and a spotlight.
- Confusion scribbles moved to a small corner so they no longer cover the picture.
- `drawing.VERSION` (now 2). On start, memories drawn by older code are redrawn once with the skill they had
  (dreams keep their look). Bump VERSION when the drawing code improves again.

## 23. Opinions still get looked up
An opinion ("Michael Jackson, one of the best musicians to exist") can't be verified, so it stays
hearsay with verdict `uncheckable` and earns no extra fuel. But its subject is now pulled out cleanly
(`classify.subject`: a name, an "about X", or plain words without feelings and chatter like "hey bozo")
and queued for a normal lookup. When it comes back he adds what he read to the memory's facts and
sources, redraws it, and replies "I can't check if that's true for everyone, but I looked up X: ...".
The wall shows "opinion · looking it up", then "opinion · looked it up". Offline, it retries later.
Opinions taught before this change are re-filed and looked up once on start.

## 24. His mind: wants, habits, salvage, mood shifts, AI-chosen moves (added 2026-12-03 at the owner's request)
Ideas borrowed in spirit (not in look or words) from another autonomous-character site. None of it earns
fuel or shows progress. Numbers are in `config.py` under "his mind".

**Why he is going somewhere** (`robot/planner.py`). Every choice stores a short true reason made from the
numbers that caused it ("his battery is low and the sun is up", "there are new lessons to put on the racks",
"it's what he usually does at this time of day"). The page shows "watching the sky at his sky-watching spot,
because he feels lonely".

**AI chooses moves (owner approved 2026-12-03; CLAUDE.md rule updated).** Needs and moods stay plain maths.
The rules score every action; the *menu* is the actions within `MENU_MARGIN` of the best score (at most 4,
never a forbidden one such as charging in the dark). With a key, shortly before his next choice the model
gets his numbers, habits, wants and the menu as JSON (never visitor text) and may reply with 1 to 3 moves and
a reason. The reply must parse exactly, the first move must be on the menu and the reason passes the visitor
text filter. Each move is checked again against the menu when it would start; moves that no longer fit are
refused by the world. Lessons arriving (work) and a nearly empty battery always stay with the rules. No key,
cap reached (`LLM_ACT_SHARE` of the daily cap, at most one call every `LLM_ACT_EVERY_MIN`), a bad reply or a
refused move: the rules pick, as before. The page marks AI-chosen moves. `python3 sim.py --ai` runs a
careless fake model that sometimes babbles or names illegal moves, to show it can't break him.

**Wants** (`robot/wants.py`). Real events raise a want with "what brought it on": a regional or global dust
storm (a panel cover), battery under 6 % (a bigger battery), a worn body with no spare parts (a box of parts),
squeaky joints (oil), two days without visitors (someone to talk to), a lesson that didn't check out (a
dictionary), more than 10 lessons waiting (a second workbench), Earth hidden by dust (a telescope), the Sun
blocking his radio (a stronger radio), a question nobody answered (a book about it, one at a time), working in
the dark (a lamp), a full shelf (a bigger shelf). At most 5 open; unanswered for 30 days he lets one go. The
owner grants a want on the admin page (with an optional note) and he is told: a thank-you, a mood lift, an
event and a diary line, and the thing appears in his world (section 28). The admin page can also "tell him something" (filtered, 140
characters), which he hears as news from his creator.

**His mind page** (`/mind`, `web/mind.html`). What he's doing, where and why (and the rest of an AI plan),
his open question, things he isn't sure about (his own guesses and partly checked or unchecked memories, with
words for how sure, plus puzzles that didn't add up), his wants with their causes, how he has felt (the last
day's arc and recent shifts with their causes), who he is (fixed lines) and the habits he noticed, his shelf
of found things, and the honesty note.

**Habits** (`robot/habits.py`). The day is split into six parts. If he spends 20+ minutes on the same activity
in the same part of the day on 6 days within 14, he notices a habit ("usually watches the sky for Earth in the
evening"), at most 6 habits and 2 per activity. A habit adds a small pull (`HABIT_BONUS`) at its time of day.
No evidence for 21 days and he lets it go. Sleep, recharging and working on lessons don't count: they come
from the clock, the sun and visitors, not character.

**Salvage** (`robot/salvage.py`, table `salvage`). A visitor leaves one of 12 small objects in one of 5
places, chosen from fixed lists (no free text), 3 a day each, 300 a day in all, at most 60 lying around. When
he finishes an action at that place he finds the oldest one half the time and decides by rules whether to
keep it: his own tastes (picked once from his seed), loneliness, a link to something he learned, and how full
his shelf is (20 max; a better-liked thing can replace the least-liked). Each find is an event with his
reason. Unfound for 30 days, the sand covers it. Kept things sit on a shelf by his tinker bench in 3D.

**Mood shifts** (`robot/moods.py`). His mood is watched each step. A new mood that lasts 10 minutes is a
shift, logged with its cause quoted from real events or numbers (`content → lonely: "nobody has visited for 9
hours"`). Falling asleep, waking up and pride fading aren't logged; the same shift at most every 3 hours and
3 an hour. The nightly diary adds the day's arc ("my day: content, then lonely, then proud.") and mentions
gifts, found things, a new habit and a new wish.

## 25. Gentle corrections and drawing what he read (added 2026-12-03 at the owner's request)
After every fact-check he tells the teacher, kindly, what he found (`factcheck.explain`, `Teacher._gentle`):
which words of the lesson the article backs up ("you got "city" right!"), which he couldn't find
("I didn't see "purple" and "towers" anywhere"), and a quote of the article's first sentence ("here's what
I read: "Paris is the capital and largest city of France.""). A lesson that doesn't check out ends with a
kind word ("no harm done. I mix things up all the time!"). A confirmed lesson gets a short "what I read"
note, and any details that didn't show up are named even though the main fact checked out (the verdict
and fuel stay as before). With an AI key, the model may write the correction instead, from the fetched
source only (fact-check share of the cap, visitor-text filter, rules otherwise). The correction is kept
as the memory's note, so the tour and reference card repeat it.

Drawings (`drawing.VERSION` 3) are now his idea of both: the lesson's things first, plus one (confirmed)
or two (partly, unclear, didn't check out) drawable things from what he read. Parts of the lesson his
reading doesn't back up get a small "?"; when a lesson didn't check out, the wrong part is crossed out in
red next to what he read (dog, wolf, crossed-out horse). Contradicted lessons now get a drawing too, and
the teach-me wall shows each lesson's drawing under his reply. Old pictures are redrawn once on start.

## 26. His own computer (added 2026-12-03 at the owner's request)
A little desk with an old beige monitor at the back of the warehouse (`robot/computer.py`, table `readings`).
It is separate from the terminal where visitors' lessons arrive. **Owner's choice (2026-12-03): Wikipedia only.**
We looked at open-web browsing, Google and YouTube. Google's Custom Search JSON API closes for everyone on
2027-01-01 and search grounding through Gemini may be billed. YouTube's Data API is free with its own key, and
the owner can ask for it later.

**Choosing it.** `browse` is an ordinary action in `config.ACTIONS`, scored by the rules (curiosity, plus a
little more when he has an open question or wishes for a book; never below `BROWSE_MIN_BATTERY`). The AI picker
can choose it only from the rules' menu, like every other move. Lessons arriving still pull him to work at once.
When he sits down, `start_session` picks what to read with plain rules: his open question, the book he wished
for, a link he saved last time, something a visitor taught him, or one of a few starter wonders
(`STARTER_TOPICS`). Things read in the last 3 days are skipped. The reason is kept and shown.

**Browsing.** In the server loop, `Computer.tick` reads one page every `BROWSE_PAGE_EVERY_MIN` while he is at the
computer: a Wikipedia search for his topic first, then a link he clicks on the page he just read. He prefers links
named in the page's lead, and never follows lists, categories or bare years. Each page uses only the fixed
endpoints in `research.py` (search, page summary, the page's article links): 3 requests, cached for 30 days,
counted in the normal lookup caps, plus his own caps (`BROWSE_PAGES_PER_SESSION`, `BROWSE_PAGES_PER_DAY`). No
reading while catching up after downtime, and no visitor-supplied URLs. Page text is untrusted data: cleaned,
word-filtered, length-capped, stored, and shown escaped. It never changes what he does.

**What it does to him.** Curiosity falls while he reads (action effects). Each page becomes a *reading* with a
drawing made by code from its text, badged "read it myself on Wikipedia". Readings are not memories: no fuel, no
racks, no hidden progress. If a page is about something a visitor taught him, that memory is refreshed (like
pondering it) and his confusion drops a little. Leaving the computer logs his trail
("browsed Wikipedia: Dog → Horse").

**On the page.** The main page has a small browser window (address bar, the page he is reading, its links, his
trail this time) and the 3D monitor shows the same page. The mind page lists what he read recently, with why, the
badge and its drawing. Simulation (`python3 sim.py --days 60`): about 4 % of his time, the same share as
wandering or pondering. He sometimes picks it up as a habit, and the need ranges are unchanged.

## 27. His brain page and what he believes (added 2026-12-03 at the owner's request)
The owner asked for his mind page to become a brain. Borrowed in spirit only (beliefs with a 0-1 sureness), not
in look or words. `/mind` is now **Bozo's brain**: a code-drawn glass jar on his head with six lobes
(Wondering, Believing, Wanting, Feeling, Remembering, Habits), a cable down to his battery gauge, and a section
for each lobe below. How bright a lobe is comes from his real numbers (curiosity and doubts, how settled his
beliefs are, open wishes, mood and loneliness, memories kept, habits). The lobe he is using right now (from his
action: browsing and wandering = wondering, pondering/sorting/drawing = remembering, sky-watching = feeling,
tinkering = wanting, a habit-driven move = habits) pulses and gets sparks from the battery; asleep, the brain
dims. Tap or press Enter on a lobe to jump to its section. Reduced motion turns the pulses and sparks off. The
caption says it is a picture of his program, not a real brain. Remembering shows his clearest memories and the
ones going fuzzy, with their strength.

**Beliefs** (`robot/beliefs.py`, state `beliefs`). Five fixed beliefs, all starting at 0.5 (no idea):
people who visit me are kind (days with visitors in the last 14, presents, unkind messages thrown away);
what visitors teach me is usually true (confirmed vs contradicted lessons in 30 days, needs 3+);
my old body will keep going (wear and spare parts); Mars can be a gentle place (dust storms in 14 days, a storm
now); I can hold on to what I learn (forgotten vs kept memories, needs 3+). Each night, from his third day,
each sureness moves `BELIEF_STEP` (0.3) of the way toward what the evidence says, kept between 0.05 and 0.95.
Words: doubts it / not so sure / half believes it / fairly sure / very sure. When the word changes and he is
clearly past the line (`BELIEF_SAY_MARGIN`), he logs a change of mind with its cause, which the diary repeats.
Beliefs are words only: they never change needs, memories, fuel or hidden progress, and none is about getting
home. Simulation: 60 days of normal visitors ends with all five fairly or very sure; with bots sending nonsense,
"what visitors teach me is usually true" falls to about 0.6; quiet weeks and storms pull the others down.
`python3 sim.py --keep-db file.db` saves the simulated Bozo so the page can be looked at with `devserver.py`.

## 28. Things he was given (added 2026-12-03 at the owner's request)
When the owner grants a want it becomes a real object in his 3D world (`robot/belongings.py`, stored in
`state["belongings"]`, drawn in `web/world.js` from simple shapes). It goes where it makes sense and he uses it
when he does the thing it is for. Each one has one small effect on one of his own activities (numbers in
`config.py` under "Belongings"; set a multiplier to 1.0 to switch it off). No fuel, no progress, no memories.

| Want | Where it goes | What it does |
|---|---|---|
| panel cover | rolled up by the solar panel; pulled over it in a dust storm | charging in a storm x1.25 |
| bigger battery | a chunky pack by his charging dock (its gauge shows his battery) | all battery drain x0.9 |
| box of spare parts | on the sand by his bench | 3 spare parts, once |
| oil | a can on his bench | wear x0.85 |
| someone to talk to | a little puppet friend on a crate at his sky spot | loneliness creeps up x0.9 |
| dictionary | open on a reading stand at his thinking spot | pondering clears confusion x1.15 |
| second workbench | by his old terminal | sorting lessons clears confusion x1.1 |
| telescope | on a tripod at his sky spot; he stands at it to look for Earth | watching the sky eases loneliness x1.15 |
| stronger radio | on his bench, its light blinks while he tinkers | tinkering eases loneliness a little |
| a book about X | stacked on his computer desk (he keeps the newest 8, up to 6 shown) | browsing satisfies curiosity +4% per book, 3 at most |
| bigger shelf | beside his old shelf; found things spill onto it | room for 10 more found things |
| lamp | a tall work lamp over his sorting spot; lights up at night while he works | sorting at night clears confusion x1.15 |

Effects only make something that already helps help a little more; they never add a new need change (except the
radio's small comfort) and never touch `ACTIONS` itself. When a gift arrives he goes to look at it for
`ADMIRE_MIN` minutes (in 3D only; his action and needs don't change). Wants granted before this change become
objects on the next start, without the visit or the parts. Look at an object up close in 3D to read what it is,
when he got it and what it does; the brain page and admin page say where each one is.
`python3 sim.py --grant` grants every wish after two days, to compare with a run where nobody grants anything.

## 29. Pip, promises, familiar faces, what's on, letters, character sheet (added 2026-12-03 at the owner's request)
More ideas borrowed in spirit (never look or words) from another autonomous-character site. All plain rules, all
work with no key, none earns fuel or shows progress. Numbers are in `config.py` under "Pino-inspired, part 2".

- **Pip** (`robot/pet.py`): a little scrap drone he built. Its own needs (charge, dust, zoom) and doings (follow, stay
  close when he is lonely, play loops around him, scout the dunes, sun on the panel, nap on his dock). Tiny effects on
  him only: company eases loneliness a little (`PET_COMFORT`), he cleans it while tinkering, a scouting trip may carry
  home something a visitor left in the dunes (he still decides). One drone-shorthand log line a night. Shown in 3D,
  as three small bars under his needs, and as "Pip's log".
- **Promises** (`robot/promises.py`): in chat, "can you look up X?" or a question about something he doesn't know
  makes a promise, tied to the visitor's salted hash, never their typed name. An open promise is the first thing he
  reads on his computer (and makes the computer a little more tempting, `PROMISE_BROWSE_PULL`). On that visitor's
  next visit (page load or chat) he tells them what he read. Not kept in 7 days: he says sorry. The brain page lists
  promises without names.
- **Familiar faces** (`robot/faces.py`, table `visits`): days on which the same hash taught, chatted or left
  something. 3 days = a familiar face (4 more things to leave, 5 a day), 10 = an old friend (also "by his charging
  dock"). The "You" card shows a visitor what he remembers about them, only to them. No new personal data.
- **What's on** (`robot/whatson.py`): about 3 small events a week (meteor shower evening, Phobos crossing, dust
  devils, drawing day, reading morning, bulb check, rack tidying) from a hash of the date, so the calendar is the
  same for everyone and can't be moved. While on, one fitting action gets a small pull; 3D shows meteors, dust
  devils or Phobos.
- **Weekly letter** (`robot/letter.py`, table `letters`): every 7th night, a rules-written summary of his week
  (optional AI rewording inside the speech cap, same filter). Shown on the site only, never emailed.
- **Character sheet** (`robot/character.py`): three fixed lines by his maker plus lines he writes himself at night
  from the last 14 days (share of waking time per activity, what he keeps, promises, visitors, Pip, repairs, calls).
  Contradicting lines replace each other; a line with no evidence for 30 nights is crossed out.
- **Entrance and minimap**: a one-per-visit welcome screen (his old show bulbs to tap, one has always been out, what
  he is doing now and what's on today), and a top-down map in the 3D view (tap it to go to Bozo).

Simulation, 60 days: action mix within about 2 points of before (browsing about 8 % vs 7 %), same need and mood
ranges, fuel unchanged by any of it.

## 30. Tim Bolts, the coffee kiosk (added 2026-12-04 at the owner's request)
The owner asked for more buildings, starting with a coffee shop that motivates research. **Tim Bolts** is an
original parody (its own name, teal-and-cream look and lightning-bolt sign; no real chain's name, logo, colours or
slogans): an old automatic kiosk somebody left at the edge of his base, still running on its own power. It sells a
"double-double" of warm oil (3 coins) and Bolt Bits, little sugared washers (2 coins). Code in `robot/cafe.py`,
numbers in `config.py` under "Tim Bolts".

- **Earning**: finishing a stint of research at his terminal (2 coins) or a reading session on his own computer
  (1 coin plus 1 per two pages, at most 3) puts Bolt coins on his card. At most 8 a day, 30 on the card.
- **Spending**: a new action, `cafe`, scored by plain rules like the others. Only possible while the kiosk is open
  (7:00 to 21:00 his time), with at least 3 coins, at most 2 runs a day. A low battery and loneliness pull him there,
  a little more after 20 hours without one. The first sip lifts battery and spirits (`COFFEE_FX`), Bolt Bits a bit
  more (`SNACK_FX`, about half the time when he can afford both), and while he is there the warm oil and the kiosk's
  chatty speaker charge him slowly and ease loneliness (the action's per-minute effects). Open in dust storms too,
  so it helps when the solar panel can't.
- **Motivation**: with fewer than 3 coins, research and his computer pull a little harder (`CAFE_SAVE_PULL`), he
  sometimes says he is saving up, and the "why" line can say so.
- Coins are pocket money only: never fuel, memories or hidden progress; visitors can't give coins; the AI can only
  pick `cafe` from the rules' menu when the world allows it. It feeds the event log ("went to Tim Bolts for..."),
  the diary, habits and a character line ("is a regular at Tim Bolts").
- **3D**: the kiosk stands right beside the arrival path at (10, 8), its window facing the path with a striped awning, a cup on the roof, a menu board
  and an open/closed light; his cup steams on the counter while he is there. It is on the minimap (teal square)
  and looking at it shows his coins and opening hours. The status strip shows his card.
- **Model** (2026-12-04): the kiosk itself is a glTF model, `web/models/kiosk.glb` (about 180 KB), built from code
  by `tools/kiosk_model.py` in Blender like his body: a bevelled booth with teal pillars and a recessed serving
  hatch (shelf, warm-oil machine, cups), a scalloped striped awning, a sign frame with marquee bulbs (one dead), a
  big cup with a bolt on the roof, bolt roundels on the sides, a back door, rust runs and drifted sand. Pieces are
  merged into one mesh per material for few draw calls. The page keeps drawing the sign text, menu, open light,
  serving arm and his cup, and gives the model's `Window` node its glowing hatch material; the old blocks are the
  fallback.

Simulation, 60 days: coffee about 1.4 runs a day (2.4 % of the time), research and browsing up about 2 points
together, other actions within about 4 points, same need and mood ranges, fuel unchanged.

## 31. His research rack (added 2026-12-04 at the owner's request)
He draws what he researched on his own and keeps it on a personal rack in the warehouse (`robot/sketches.py`,
table `sketches`).

- **Picking a page**: when he gets up from his computer, half the time (`SKETCH_CHANCE`) he picks the page he liked
  best from that session: the one with the most things he could draw, a little extra for the page he searched for
  and for pages with a description, plus a whim. Pages already on his rack are skipped. Up to `SKETCH_QUEUE` pages
  wait.
- **Drawing it**: a waiting page makes his easel a little more tempting (`SKETCH_DRAW_PULL`, and the easel no longer
  scores low just because he has no memories yet). The next time he picks `draw`, he draws that page instead of
  doodling an old lesson ("why": "he wants to draw X, something he read about himself"). When the drawing time
  ends, the picture is made by `drawing.spec` from the page's title, description and first sentence at his current
  skill (never copied from the web), stored with the page's title, description, first sentence and Wikipedia link,
  and logged ("drew X from his own reading and pinned it on his research rack"). If a lesson arrives first he
  leaves the easel and the page keeps waiting.
- **No fuel, no progress**: like his reading, these drawings are not memories and not lessons. They earn no fuel,
  add no lesson racks, do not change drawing skill and show no progress. He keeps the newest `SKETCHES_KEEP`; the
  rack shows the newest `RESEARCH_RACK_SLOTS` (12).
- **Seeing it**: `GET /api/research_rack` (badge "my own research", a short tour in his voice, only a Wikipedia
  link). In 3D it is a crooked, home-made rack by the
  back wall, between his computer desk and the second bench, 3 shelves of 4 pictures, newest top left. Looking at a
  picture shows its title; clicking it opens the same tour card as the lesson racks. The page also shows the rack
  under the warehouse section, and refreshes it when he starts or finishes a drawing (`state.sketching`).

Simulation: about one research drawing a day (0.98/day over a year); `draw` goes from about 3 % to 6-7 % of the
time, mostly from tinker and ponder; need, mood, memory and fuel numbers stay in the same ranges.

- **Model** (2026-12-04): `web/models/research_rack.glb` (about 80 KB), built from code by
  `tools/research_rack_model.py` in Blender like the kiosk: scrap-pipe posts with welded joints, cork boards to pin
  drawings on, teal shelves on brackets, a crossbar with a sign board hung above it (the page draws "MY RESEARCH"),
  a clip lamp, a jar of pencils, pins and a crumpled try on the floor. The block rack is the fallback. Empty spots
  show a blank sheet with a "?" pinned up, so a new rack doesn't look broken.

## 32. Weather and seasons, dreams told in the morning, a garden, wear and repair, a neighbour, little habits (added 2026-12-04 at the owner's request)
Six ideas to make him feel more alive, all on plain rules, all working with no key. None of it earns fuel, adds lesson
memories (except the nightly dream, as before), changes verdicts or shows progress. Numbers are in `config.py` under
"More alive, part 3".

- **Weather and seasons** (`robot/weather.py`). Seasons are real Mars seasons from the solar longitude Ls
  (`mars.solar_longitude`, Allison & McEwen 2000 as used by Mars24; checked against Ls 0 on 2022-12-26 and 2024-11-12),
  so each lasts five to seven months. His spot is in the south by default (`BOZO_MARS_LATITUDE`, -40): autumn now
  (Ls about 31 on 2026-12-04), winter from about June 2027. It never rains on Mars, so his weather is what Mars has:
  morning ice fog, thin water-ice clouds (commoner around Ls 40-140), frost on cold mornings (gone by noon, straight to
  air), light ice-crystal flurries on winter nights, windy days, blue sunsets, and the dust storms from section 17, now
  likelier in southern spring and summer (`STORM_SEASON`, about the same yearly total). Each day's weather is a hash of
  the date and the season (like "what's on"), so it is the same for everyone and can be forecast. The frequencies and
  the "about" temperatures are tuned for the story, not measured, and the site doesn't state them as facts. Effects:
  a little less sun on grey or foggy days, cold nights cost a little battery, grey days are a little lonelier,
  daylight is half an hour longer in summer and shorter in winter, fog, wind and flurries keep him in, frost tempts him
  out to build a **frostbot** by the door, and a clear sunset pulls him to his sky spot (watching it eases loneliness
  more). In 3D: falling ice crystals, pale frosty ground, fog, drifting ice clouds, a blue sky at sunset, the frostbot.
- **Dreams** (`robot/dreams.py`). The nightly dream (section 3) now mixes two of *that day's* memories (taught, racked
  or recalled in the last 30 hours; older ones only fill in), uses one of many hand-written patterns, picks up a bit of
  his day (the weather, Nimbus, Pip, his plants, Tim Bolts, a gift) and his mood. When he wakes he tells it (thought
  bubble and log), visitors see it on the page until 2 pm ("Bozo has something for you"), chat answers "what did you
  dream?", the next diary repeats it, and the brain page keeps a dream journal of the last 7.
  *Fixed 2026-12-09 (owner: "his dreams don't make sense").* A dream is only about things he can picture: a thing
  from his drawing table named near the start of a memory ("a bee", "a cloud") or a named person, never an idea word
  ("reduced", "mass", "sleep") or a messy topic key ("bee bee"). The two things are different, said with a/an or a
  plural ("the whole audience was dogs"), and one detail he really knows comes along when the memory's own words say
  it ("the dog barked the whole time"). The dream picture draws exactly those two things (a crowd of the "many" one)
  instead of shuffling bits of two old pictures. Pictures: what he read is only added to a picture when the reading
  backs the lesson up (confirmed, partly, contradicted), not on an "unclear" match, which can be the wrong page; a
  caption is only a name when the lesson starts with it ("In meteorology..." is captioned "cloud"); a hello with
  only chatter words is a greeting, not a lesson. Drawing VERSION 4 redraws old pictures once (dreams keep theirs).
- **His garden** (`robot/garden.py`). A small greenhouse of spare panel glass west of the door, an old seed tin from
  his show trunk. Two pots to start, one more per 20 skill, up to six. Each kind takes its own days to flower (radish 14
  to cactus 45), faster in summer, slower in winter, at night and in storms. Pots dry out in about 2.5 days; thirsty
  plants wilt and, after a few more days, die. After 5 days in flower he picks the plant, saves 2-3 seeds and plants
  again. The `garden` action is scored by thirst, an empty pot, a plant ready to pick and a little curiosity (daylight
  only, not in a thick storm), and gently eases curiosity, confusion and loneliness.
- **Wear and repair by part** (`robot/body.py`, `robot/fixit.py`). Treads, right arm, neck joint, eye lens, voice box and
  body plates wear on their own: treads in the dunes, the arm at the easel, bench and greenhouse, the neck at the sky
  spot, eye and plates in dust storms, plates on frosty mornings. `wear` (his overall condition, as before) is their
  average pulled up a little by the worst. A spare part fixes the worst part properly and the rest a little; with no
  spare part he oils a squeaky joint. **Sprocket's Fix-It Booth**, an original automatic repair booth east of his
  panel (9:00 to 17:00), services him for 5 Bolt coins when a part is badly worn (at most every 3 days): worst part
  -70, the rest -20. Worn parts show in 3D (a tilted neck, a flickering eye, juddering treads) and on the page.
- **His neighbour, Nimbus** (`robot/neighbour.py`). An original character: a tall, precise weather-station robot with a
  spinning wind cup on her head, at a station over the ridge. They meet on his second day. Friendship (0-100, words
  only) grows with each visit (more slowly near the top), dips after an argument and grows again when they make up.
  She comes over now and then by day; he can roll over (`visit`, once a day, scored by loneliness and friendship,
  never at night or in a thick storm). Visits ease loneliness; sometimes they argue (fixed silly topics, or a bet on
  tomorrow's weather that the next day settles); she may tighten a worn part; she always gives the forecast (right
  about four times in five). She never teaches facts or touches memories, fuel or progress.
- **Little habits** (`robot/quirks.py`). Mannerisms with triggers in his real state: humming while content and busy
  with his hands, fiddling with his bow tie when muddled, tapping his antenna while thinking, counting rivets when
  lonely, wiping his eye lens on dusty days, talking to his plants, waving goodnight to Earth. Done on 5 days in 14 they
  become his (and come more often); 21 days without, he grows out of them. A **favourite spot** (where he spends the most
  happy minutes, fading nightly; dock, panel and racks don't count) and a **morning routine** (the same first thing on 5
  of the last 7 mornings) each pull a little. In 3D: music notes, hand-to-bow-tie, tapping the antenna and so on.

Also: the character sheet can say he potters in his greenhouse, is good friends with Nimbus (or argues with her and
always makes up) and can't resist a frostbot; with more possible lines it now holds 10 and a new line waits for room
instead of pushing out one that is still true (this stops lines flickering on and off). The diary drops smaller items
on a busy day so the sign-off always fits. `python3 sim.py --ending-now --keep-db file.db` simulates up to today, to
look at with `devserver.py`.

## 33. Explore modules on the website (2026-12-05)
Read-only extras on the main page, all in `web/extras.js` and `robot/explore.py`. None of them changes his
needs, memories, fuel or progress.
- **Lighting**: the page's background glows follow his Mars hour (dawn, butterscotch day, blue dusk, night)
  and dim while he sleeps.
- **Live strip**: his last three events under the 3D view.
- **Search** (`/api/search?q=`): visitor text is cleaned, capped at 60 characters and only used as bound
  SQL parameters. Searches memories (forgotten ones shown faded), lessons and diary lines.
- **Welcome**: three tips on a first visit, remembered in the browser.
- **Sound**: optional, off by default, made in the browser (Web Audio): a quiet hum and short beeps when his
  thought changes. Nothing is downloaded.
- **Memory map** (`/api/map`): his living memories as stars, joined when they share a word root. A view,
  not a progress meter: it has no count, score or goal.
- **Question board** (`/api/questions`): his open question, earlier questions he still can't answer, and
  answered ones. "Answer" only pre-fills the normal teach box, so every answer goes through the usual
  safety filter and fact-check.

## 34. Near-realistic look for the 3D world (2026-12-05, owner asked "a remodel with near-realistic visuals ... with Blender")
Looks only: no game rule, spot, collision or timing changed.
- **Surfaces from Blender** (`tools/realism.py`): procedural node recipes (Mars regolith with ripples and pebbles,
  corrugated painted steel with rust streaks, concrete with stains and seams, crumbly rock, a fine grime/scuff layer,
  wood, rust). In `blender/bozo_world.blend` every plain material wears one (`world_model.py` calls `dress()`;
  `--plain` builds the old flat look). The same recipes are baked to seamless 512 px WebP maps (colour, roughness,
  normal; 1024 px for the sand) in `web/textures/`, about 560 KB in all. Made from code, no photos.
- **Page** (`web/world.js`): sky dome with a sun glow, image-based lighting from that sky (dimmed under the
  warehouse roof), AgX tone mapping, soft sun shadows that follow you, lumpy textured rocks, textured ground, walls,
  roof and floor, and the grime layer on every other model (box-projected UVs in metres, so no change to the .glb
  files). Night light turns cold blue. Glowing, see-through and printed parts are left alone, so mood eyes, the
  battery bar, screens and signs still work.
- **Phones** get `low` quality automatically (pixel ratio 1.5, 1024 shadow map, no fine bumps on small parts).
  `?gfx=low|high` forces one, `?gfx=flat` shows the old flat colours. The server serves only
  `/textures/<name>.webp` from `web/textures/`.

## 35. Chatting feels like talking to him (2026-12-05, owner asked "make him feel like he's really talking to you")
`robot/talk.py` and `robot/chat.py`. Plain rules; an AI key only rewords one line. The lesson, fact-check,
promise and limit rules of section 19 are unchanged.
- **He answers in lines, not a block.** `/api/chat` now also returns `parts` (one to three lines: an opener,
  the answer, a question back), `typing` (ms of "typing..." before each line: longer lines, a drained or sleepy
  robot and a muddled one type slower), `emote` (how he moves in 3D), `asks` and `chips` (quick replies).
  `reply` is still the whole text, so older pages keep working.
- **He speaks first.** `GET /api/chat/hello` (read only, once per conversation) gives an opener that depends on
  how he is: woken up (yawn), busy racking a lesson, low battery, lonely, muddled, proud of something he learned
  today, or the weather. Someone he has chatted with before is greeted by what he remembers about them.
- **He asks back** and understands the answer: "and you? how are you?", favourite animal / food / colour / place /
  season / game, "do you like dogs?", "what should I learn next?", his own open question ("what is a volcano?").
  An answer to "what is a X?" ("an animal that barks") becomes the lesson "A X is an animal that barks" and goes
  through `Teacher.teach` like any lesson. A favourite he knows nothing about becomes a promise to look it up.
  A fact always wins over an answer. He doesn't ask again if his question was ignored, and lets it go.
- **Conversation memory.** RAM only, by salted hash: the last 8 lines, his open question, gone after 30 quiet
  minutes or a restart. Never written to disk.
- **Pals** (kv `chat_pals`, by salted hash, at most 400, oldest dropped): number of chats, last time, the last
  coarse feeling ("good"/"low"), up to 4 favourites as one short safety-checked word each, and up to 5 topics
  *from his own memory* that came up. No chat text. Next visit: "are you feeling better than yesterday?",
  "you're the one who likes octopus, right?", "who am I?" lists them.
- **3D view** (`web/world.js`, event `bozo-talk`): while typing he stops walking, turns to you, tilts his head
  and blinks his bulb; each line shows in a speech bubble (readable from further away) with a pose: wave, nod,
  think (hand to chin), shrug, happy bounce, arms up, sad droop, yawn, looking up; a question ends with a
  head tilt. Typing in the chat box makes him turn and listen (`bozo-listen`). With sound on he beeps each line.
- **Page:** typing dots, lines pop in one at a time, quick-reply chips, the placeholder says "answer him..." when
  he asked something, and the chat survives tab switches and reloads in this browser tab (sessionStorage only).
- **AI key (optional):** the model gets the conversation so far, his mood, battery, weather, last dream and what
  he remembers about the visitor, and may reword only the middle line, inside `LLM_CHAT_SHARE` of the daily cap.
  If his own question follows, a model line that asks a question is dropped for the rules line.
- Nothing here changes needs, memories, fuel, verdicts or progress (tested).

### 35b. Everyday small talk, without knowing too much (2026-12-05)
The owner wants him lively in ordinary chat, "but I don't want him to know too much", and the public must
still be what teaches him. `robot/smalltalk.py`:
- **Everyday topics** (music, films and shows, games, sport, food, pets, school, work, family and friends, trips,
  parties, phones, the sky): he reacts like a lost robot, curious and a bit confused, relating it to his own small
  world (racks, Pip, Nimbus, the dunes, Tim Bolts, his half-remembered show days), using the visitor's own word,
  and often asks what it's like. None of these lines state an Earth fact. Real knowledge still only comes from
  lessons that pass the fact-check.
- **About him:** his favourites (Mars-sized: rust, volts, the hum of his charger, Pip; with no answer he asks for
  theirs and remembers it), his foggy past as a show robot, robot jokes, laughing at theirs, and knock-knock
  jokes ("who's there?" / "lettuce who?"). "Do you like X?" about something unknown: he can't decide yet and asks
  to be taught. "ok", "no" and "hi" are no longer rejected as too short.
- **Fallback:** instead of "interesting! tell me more?" he picks the visitor's most telling word and says it back
  ("pirates... I'm adding that to my list of Earth words").
- **Chat lessons need the shape of a fact** (`FACT_VERB`: is, are, has, can, makes, was born, invented...), so
  chatter like "long day at work" no longer becomes a hearsay lesson. The teach box is unchanged.

## 36. The greenhouse as a working life-support facility (2026-12-05, owner asked "make the greenhouse real and the job bozo does as well, I want to see machines working for oxygen, water and other things")

- **The building** (`tools/greenhouse_model.py` -> `web/models/greenhouse.glb`). An arched pressure hull of glass on
  white steel ribs, 18 m long, 9 m wide, 5 m tall, on a base wall of regolith bags, west of his base (centre -19, 9),
  entered through an airlock with sliding doors that open for you and him. A 1.6 m grated aisle runs from the airlock to
  the control console; two raised grow beds (his six pots on the south one, seed trays on the north) and two hydroponic
  channels sit under grow lights; the machines fill the west half; a solar array and an ice drill with a sledge of ice
  stand outside, with the CO2 intake mast and a hydrogen vent through the roof. Every size and place is in
  `web/gh_layout.js` (plain JSON after `export default`), read by both the page and the Blender script.
- **The machines** (`robot/greenhouse.py`, plain rules every minute, numbers in `config.GH_*`): solar array, battery bank
  and a backup fuel cell (on the oxygen maker's hydrogen); an oxygen maker (electrolysis) with storage tanks and a
  regulator that holds the air near 21 %; an air handler (fans, dust filter, a pump for Mars air: CO2 for the plants and
  pressure top-up); water recovery (ice hopper and melter, a condenser for the plants' breath, filters, a 250 L tank);
  drip irrigation with a nutrient doser; a heater against -70 C nights; grow lights for nights and storms; the pressure
  hull (70 kPa). Low battery sheds the lights, then the oxygen maker, the heater last; in a big dust storm (strength
  over 0.6) it hunkers down: no grow lights, thermostat 10-14 C, oxygen tanks kept half full. Machines wear while they run and
  fault by chance (more when worn): a clogged filter, a frozen ice line, a burnt-out element, a leaking seal... A fault
  stops that machine and the readings drift (cold nights, stale air, falling pressure, dry pots). The room's light,
  warmth, CO2, food and pressure set how fast the plants grow (`garden.env`); cold or thin air hurts them.
- **His job**: the `garden` action is now a shift. It plans jobs: fix faults (heater and hull first), hand-water if the
  drip line is down, brush dust off the panels, haul ice from the drill, mix nutrients, read the gauges into his
  logbook (and service the most worn machine), then tend the plants. Faults and chores add to the garden score; a real
  emergency (freezing, losing pressure) gets him out of bed at night (`GH_NIGHT_CALL`). His needs change only through
  the `garden` action as before; nothing here touches fuel, memories or progress.
- **What you see**: status lamps (green, standby, red blinking on a fault), gauge needles, the air handler's fan, bubbles
  in the oxygen maker, the water, ice and nutrient levels, the heater's glow, the battery bar, grow lights and their
  pink light at night, drips on the pots, an amber beacon on the airlock when something needs him, and a console
  screen with live readings. He walks round the hull and through the airlock to the machine he is working on, and
  poses for the job. Each machine has a label when you look at it. The page's "his greenhouse" card lists the machines,
  readings, alarms, what he's doing and his logbook; in chat he mentions a broken machine.
- **Speed**: the model is merged by material (about 40 meshes); moving parts are small and cast no shadows; two
  point lights (always present, dimmed by day) so shaders never recompile. Works with `?gfx=flat` and `?model=off`.

## 37. The website version: same brain, in the browser (2026-12-06, owner asked for a browser-only site on GitHub Pages, locked with a password, with an admin page)

Owner chose (2026-12-06) to run the existing Python brain in the browser with
Pyodide rather than rewrite it in JavaScript, so there is still one brain.

- `web/mode.js` says `BOZO_SERVER = false`; the Mac server answers `/mode.js`
  itself with `true`. In server mode `web/browser/boot.js` does nothing.
- `web/browser/boot.js` (every page, before anything else): the password lock
  (PBKDF2-SHA256 via Web Crypto against the hash in `web/browser/lock.js`,
  remembered per device unless unticked), then starts the brain and answers every
  `fetch("/api/...")` from it. Only one tab runs the brain (Web Locks); other tabs
  ask it over a BroadcastChannel and take over when it closes. Cookies the server
  would set (creator) are kept in localStorage and sent back. Admin requests get
  the admin token automatically: the lock is the admin check on the website.
- `web/browser/worker.js`: loads Pyodide 0.27.8 + sqlite3 from jsDelivr, the
  `robot/` files listed in `web/browser/files.json`, and the saved database from
  IndexedDB; ticks every 20 s; saves after each tick or change. Export, import,
  start over and AI settings are worker commands.
- `robot/browser.py`: `BrowserApp` (the Mac `App` without the backup folder),
  `handle()` (runs the Mac `Handler` without a socket), `install_browser_http()`
  (urllib through the browser's synchronous XHR in the worker, only to Wikipedia,
  Wikidata and Google's AI API; adds `origin=*` for Wikimedia and sends the
  User-Agent as `Api-User-Agent`).
- Each browser is one visitor (`contributor_hash` of a per-browser salt), so
  fuel rules still count distinct teachers; on a personal locked site that is
  mostly the owner, which is fine: nothing about progress is shown.
- Honest limits: the password is light protection on a static site; an AI key in
  localStorage can be read by anyone using that browser.
- Tested: `tests/test_browser.py` (bridge, export/import, catch-up, 60 simulated
  days through the page API with reloads). In Chromium the brain is ready in
  about 3-5 s after the first download and a 30-day catch-up takes about 2.5 s.

## 38. Twenty more things: him and his world (2026-12-06, owner approved a list of 20 ideas, "make his progression slow ... I don't want him to become superman in one day")

All plain rules, all work with no key. None of it earns fuel, adds lesson memories, changes verdicts or
shows progress toward home. The owner's rule shapes every number: things arrive over days and weeks,
with daily caps and slow calendars. Numbers live in `config.py` under "Twenty more things". The engine
calls everything through one module, `robot/life.py` (step, scores, start, finish, nightly, thought, mood,
fx, wear, storm end, `/api/state` "life" and `GET /api/more`).

**Slow start for a running Bozo.** `robot/life_clock.py`: a Bozo who was already alive when the update
arrives gets `life_since` = the day of the update, and the calendars below count from it, so he finds the
workshop, gets his first mail and first upgrade vote one by one over the next weeks.

Him
1. **He asks about shaky lessons** (`asking.py`): in chat, now and then, "someone told me X. is that right?"
   about a lesson that was partly true, unclear, unverified or only his guess. Yes / no / not sure is kept
   per lesson, once per visitor hash, and shown on the "Him" tab. Opinions never change a verdict or fuel;
   thinking about it refreshes the memory like his own recall.
2. **A voice** (`web/more.js`): a header toggle, off by default, uses the browser's own speech
   (no paid service, nothing downloaded) to read his chat lines and, at most every 45 s, a new thought.
   Pitch and rate follow his mood (high and quick when proud or scared, low and slow when tired or sad);
   it prefers a robot-sounding system voice when there is one.
3. **Collections** (`collection.py`): rocks, bolts and seeds from fixed lists, found on wanders, trips,
   gardening and tinkering, at most one a day; keepsakes come from mail, the market, Nimbus and storms.
   24 on the shelf; when full he keeps a new find only if he likes it more than his dullest.
4. **Fears and comforts** (`fears.py`): storms (75) and the dark (55). Scared while awake in a storm, or out
   in the dark doing something outdoors (not at his own sky spot), with a "scared" mood. He holds his
   comfort thing (his favourite find, at first the brass bell from his show trunk), which eases loneliness.
   Getting through it awake makes him braver by 1.5, once a day per fear, never below 15. A big storm
   (strength 0.45+) sends him to `shelter` in the back of the warehouse.
5. **Birthdays** (`birthdays.py`): his found day every year (event, a cake, bunting over the door, a lift);
   sol milestones (10, 50, 100 ... 668 = a Mars year); the day you met him (from the visits table, by hash):
   30, 100 and 200 days and yearly, said in chat.
6-7. **Notebook and learning to read** (`reading.py`): reading level 0-10 from the different words in his
   remembered lessons (10, 30, 60 ... 1200 words), up at most one step every 10 days. Words only on the page.
   One short notebook line a night from the day's events, misspelled less as he reads better; at low levels
   some words in his thought bubble come out misspelled. Facts and chat answers are never changed.
8. **Bad days** (`badday.py`): about one day in 14 (not his first 4) he wakes up grumpy, mood "grumpy" while
   awake until 20:00. Three cheers lift it: kind words in chat (at most two per visitor), a coffee at Tim
   Bolts, a visit from Nimbus.
9. **Upgrades visitors choose** (`upgrades.py`): first vote on day 10, then at most every 21 days, open 4
   days, three options, one vote per visitor hash (`POST /api/upgrade`, fixed keys only); no votes: he
   picks what fits him. Wheels (tread wear x0.7), headlamp (dark fear -25, deep caves), taller antenna
   (signals 4 days sooner), solar wings (recharge x1.08), eye wiper (storm eye wear x0.6), music box
   (eases loneliness when he's very lonely). All six take about half a year.
10. **Nicknames** (`nicknames.py`): fixed word lists only. A familiar visitor gets one from their hash (told
   once in chat, then sometimes used); Pip on about day 7; Nimbus once they're friends; shelf finds after 3
   days (one a day).

His world
11+19. **The Rusty Hammer workshop and building projects** (`workshop.py`): an original old workshop with a
   tool arm called Hammy, found on a wander from day 5. Projects in order: swing, wind chime, bridge over the
   gully, sky bench, Pip's house, radio tower, welcome sign. Each needs scrap (from wanders and trips) to
   start and only 40 minutes of work a day count: a swing takes about a week, the radio tower over a month,
   all seven about four to six months. Built things stand in 3D and do one small thing each.
12. **Visits with Nimbus you can see** (`nimbus_talk.py`): each visit leaves a short transcript (hello, a
   bit of chat, a trade at most weekly, the argument if there was one, goodbye) on the "His world" tab.
13. **Storms bury things** (`buried.py`): after a regional or bigger storm, half the time one of his things
   is buried (a shelf find or an odd thing); sometimes an old thing from before he came is uncovered. Wanders
   and trips dig them up. Shelter is in item 4.
14. **His night sky** (`stars.py`): after dark and clear, a 30 % chance a sky-watch names a new star (one a
   night, 60 at most); every five loose stars make a constellation named after a checked lesson topic or
   one of his own things. His made-up map, drawn on the page; the 3D stars are unchanged.
15. **Mail by rocket** (`mail.py`): from day 6, every 9-20 days a rocket lands by day: a letter, a postcard
   (drawn by code) or a parcel (keepsake, seeds, oil, rarely a spare part). Never says who sends it.
16. **A beetle-bot** (`beetle.py`): found under a rock on a wander or trip from day 8; gets hungry, he gives
   it oil while he tinkers, builds, gardens or charges; follows him in 3D; eases loneliness a little; if
   neglected it wanders off and comes back the next morning.
17. **Market day** (`market.py`): a fixed calendar (hash of the date, about 1 day in 10), 10:00-16:00; four
   original traders (Old Rattlecase, Madame Ohm, Sprig, Grumbles); up to two trades for coins or a shelf
   thing.
18. **Places to explore** (`places.py`): the Big Crater, the Whispering Caves, the old crashed probe; one
   long trip a day at most (daylight, battery 50+, no storm), from day 3. Each next discovery needs more
   looks (2, 3, 4...); the deep caves need a light, the far side of the crater needs the bridge. 20 steps
   in all, about eight months. His own childlike guesses, not facts about Mars.
20. **Signals from home** (`signals.py`): from day 14, at least 18 days apart (14 with the radio tower or
   antenna), a clear night at his sky spot may bring the next of 12 fixed, vague fragments (a rhythm, a
   tune, "showtime", laughing, his name tapped out). It never says who or where, never answers, never leads
   to contact, a reunion or a trip home; after the last one only faint repeats. The text is a draft the
   owner can change.

Page: two new tabs, "Him" and "His world" (`web/more.js`, `GET /api/more`), status pills (market day, mail,
found day, grumpy, scared) and the voice toggle. 3D (`web/world_more.js`): the workshop, built projects and a
plank pile for the one going up, market stalls with traders, the landing pad and rocket, the beetle-bot, the
gully, the crater, the caves and the probe far out in the dunes, bunting on his found day, and spots for the
four new actions. The minimap shows the workshop, market and pad.

Simulation (365 days, ~10 visitors a day): the "Slow growth" table at the end of `sim.py`'s
report. Reading level 2 at a month, 5 at two months, 10 at about nine months; first building at two weeks,
all seven by about six months; places finished at about nine months; the 12 signal fragments over about
nine months; storm fear 75 to 64 in a year.
Action mix within a couple of points of before (explore about 3 %, workshop 1 %, market 0.4 %, shelter
only in big storms), need ranges the same, fuel by bots and teachers unchanged.

## 39. One shared Bozo, kept alive by GitHub (2026-12-06, owner: "I want bozo to be 1 file, anyone can visit him to view his progress from when we started")

Section 37 put a separate Bozo in every browser, which looked like "his data got wiped" on a
second device. Now there is one Bozo for everyone. The owner chose GitHub (free, no server)
over a free Python host (no timers, so no research while nobody visits), Firebase-only (its
free plan can't run code) and the Mac with a tunnel (offline when the Mac sleeps). He also
approved his Firebase project's free Spark plan as the visitor mailbox.

- **Wake-ups** (`.github/workflows/bozo-wake.yml`, `tools/wake.py`): a timer: by day (6 AM to 11 PM Toronto)
  at :07, :22, :37 and :52, at night once an hour (owner 2026-12-07). Each run opens his memory, lives the minutes since the last run one by one with
  the full life loop (`robot/live.py` `LiveApp.tick`, own research included; gaps over 3 h,
  when GitHub's timer stalled, use the old coarse catch-up), reads his mail, then stays awake
  in real time for 6 minutes and saves. One run at a time (concurrency group).
  **Update (owner, 2026-12-07):** he now lives on the owner's Mac, awake all the time
  (`python3 tools/home.py`): one long wake-up that saves and pushes to `bozo-live` every 5 minutes,
  so the site still shows him while the Mac is on. The GitHub timer is off (manual backup only);
  the Firebase mailbox stays set aside unless FIREBASE_SERVICE_ACCOUNT is set on the Mac.
- **His memory** lives on the `bozo-live` branch as `vault/robot.bzv`, locked with
  `robot/vault.py` (HMAC-SHA256 counter-mode stream + HMAC tag, standard library) and the
  `BOZO_VAULT_KEY` secret, because the repo is public and the file holds hidden state (fuel,
  progress, visitor hashes). Each save is one parentless commit, force-pushed, so the branch
  never piles up old copies. The first run starts from `live-seed/robot.bzv` (the Mac Bozo).
- **What the site shows** is `public/*.json` on that branch, written by the very same public
  request handler (so nothing hidden is in it; the test checks), plus `public/admin.bzv`
  (the admin page's data, locked). Paged lists are saved whole and paged in the browser;
  search runs in the browser over `search.json`. `web/browser/boot.js` answers the page's
  `fetch("/api/...")` from these files (`window.BOZO_LIVE` in `web/browser/live.js`).
  Pages are open to everyone; only the admin page keeps the password lock.
- **Mailbox** (`robot/mailbox.py`, `firebase/firestore.rules`): what visitors send (lessons
  with their name, chat, gifts, votes) is one Firestore document each. Rules: anyone may
  create one small item of a fixed shape (path from a fixed list, raw JSON up to 2,000
  characters, a random browser id, server time) and read one item by its id; nobody can
  list, change or delete. The runner signs in as a service account (RS256 via the `openssl`
  command), reads new mail (60 per wake-up at most), replays each item through the request
  handler as that visitor (`MailHandler`: each browser id is its own salted hash, so the fuel
  rule still counts different teachers), writes his reply onto the item, and deletes answered
  mail after 14 days. The visitor's page checks for the reply and shows it ("from Mars").
- **Admin**: the owner pastes the vault key into the admin page (kept in that browser). It
  opens `admin.bzv`, downloads his memory file, and signs admin actions (HMAC with the key)
  which travel through the mailbox; unsigned admin mail is refused. "This is me" marks the
  owner's browser id as the creator. The AI key and cap are GitHub secrets/variables.
- **Honest limits**: answers arrive at the next wake-up (up to about half an hour; GitHub
  can run timers late). Visitors don't get a personal "you" view yet. The free Firestore
  quota is 20,000 writes and 50,000 reads a day; a flood beyond that closes the mailbox until
  the quota resets, and Bozo himself is unaffected. GitHub pauses timers in a repo with no
  activity for 60 days; his own saves are pushes, which should count as activity.
- Tested: `tests/test_live.py` (vault round trip and tampering, the browser's vault.js opening
  a Python-locked file and matching signatures, no hidden state in public files, paging, mail
  shape checks and signed admin, Firestore client with a fake transport, a full wake-up, and a
  simulated week of half-hourly wake-ups with nobody visiting: he keeps living, needs stay in
  range, and he researches on his own several times a day).

## 40. His own inventions, growing with what he knows (2026-12-07, owner: "create basic projects to start, as he continues to create different things and explore wikipedia, his knowledge slowly develops into bigger better creations")

`robot/inventions.py`, shown in a new "His inventions" card on the "His world" tab (`web/more.js`). Plain rules,
no key, never fuel, memories, verdicts or progress toward home.

* **Ideas from what he really knows.** Each invention is about one to three things taken from his checked
  lessons (confirmed or partly, still remembered, not superseded) and pages he read himself on Wikipedia.
  It keeps where each came from ("Maya taught me about trains", "I read about Windmill on Wikipedia").
  Opinions, unchecked hearsay, contradicted lessons and anything that looks like a real person (born/died,
  job words, life years) are never used. Names come from fixed patterns per kind; topic text is filtered
  again, length-capped and shown with textContent.
* **Seven kinds, slowly:** little scrap models, toys that move, gadgets (two ideas), machines, little programs
  on the workshop's old terminal, big working models (three ideas), simulators. He steps up one kind only
  when all hold: he made `INV_PRACTICE` (3) things of the kind he makes now, he knows enough different checked
  things and has read enough pages (`NEEDS`), his reading level is high enough, and `INV_LEVEL_GAP_DAYS` (18)
  passed since the last step. Checked at night (`life.nightly`). No skipping, nobody can speed it up.
* **Shares the bench.** Same `workshop` action, same 40 minutes a day; fixed projects and his own ideas take
  turns (after a fixed project, one of his own). Scrap cost 0-8 by kind; work 80 minutes (a model, about two
  days) to 1100 minutes (a simulator, about four weeks).
* **Not every one works.** Chance it works grows with practice at that kind and drops a little for bigger
  kinds; flops count as practice. A working one eases curiosity and loneliness a little.
* **Page:** the kinds as chips (later ones are "?" until he reaches them, no numbers or bars), a line in words
  on what he still needs, the one on the bench with a blueprint drawn by code (more parts for bigger kinds,
  unbuilt parts dashed), and the newest things he made with "it works / sort of works / didn't work".
* State lives in `s["inv"]` (last 40 kept), so the shared Bozo keeps it in his vault like everything else.

Simulation (365 days, 10 visitors a day, `sim.py` "Slow growth" table): first own invention around
week three, toys at about two months, machines at six months, simulators at about a year, 20 made in the
year. With fewer teachers he stays on the smaller kinds for much longer.

## 41. Notes on his computer, and everything he has read (2026-12-08, owner: "make it so anyone can view bozo's computer and put stuff on it so he can research and bring up his fun and curiosity levels", "also to keep track on what he reads")

Anyone can see his computer on the site (it was already public) and now stick a note on its screen: a
Wikipedia topic, or an English Wikipedia link (`robot/notes.py`, `POST /api/note`).

- **Wikipedia only.** A link is turned into its article title and never fetched; any other link, other
  languages and special pages (User:, Talk:, File:, Special:, "List of ...") are refused. The title goes
  through the lesson word filter, injection, personal-data and gibberish checks, 80 characters at most.
  His computer still only calls the fixed search/summary/links endpoints in `research.py`.
- **Limits.** Per visitor (salted hash): 3 notes a day, at most 2 waiting at once. Everyone together: 60 a
  day, 24 on the screen at once. Duplicates and topics he read in the last 2 days are refused. Unread notes
  fall off after 21 days. A banned visitor's notes are refused.
- **What it does to him.** A new note: curiosity +5, loneliness -3, but only for the first 4 notes of a
  day, so nobody can pump his needs (there is no "fun" need; curiosity is the one that pulls him to the
  computer). A waiting note makes his computer a little more tempting (+0.08, like a promise). When he
  sits down, the oldest note is what he looks up (after promises), one note per sitting and at most 6 a
  day; then he follows links as usual. Reading it: loneliness -3, confusion -1, a thank-you thought and a
  log line naming the sender's optional name. It is still only reading: no fuel, no lessons, no progress.
- **Reading history.** Every page he reads is kept (last 500; a running total is kept for ever in
  `readings_total`) and shown under "Everything he's read" on his computer, newest first, with why he read
  it ("Mia left a note on his computer about Volcano", "a link on the Dog page", ...).
  `GET /api/readings?before=` pages it; on the shared Bozo it is `public/readings.json`.
- **Reaching the Mac Bozo.** Notes travel through the existing free Firebase mailbox (s39). The Firestore
  rules gain `/api/note` (the owner republishes `firebase/firestore.rules`). `tools/home.py` opens the
  mailbox when it finds the Firebase service-account key file (`*firebase-adminsdk*.json` in ~/Documents or
  ~/Downloads, or `FIREBASE_KEY_FILE` in the keys file); this also delivers visitors' lessons and chat to
  the Mac Bozo. He reads mail every minute; the note shows on the site at his next save (about 5 minutes).
- Simulation (`python3 sim.py --days 60`, 15 visitors a day, 20 % leave a note): about 2.8 notes read a
  day; browsing 7 % to 11 % of his time (the notes add sittings), battery stays above 15, need ranges
  unchanged. Bots scenario: a bot spamming notes 200 times a day gets 3 a day through.
- Tests: `tests/test_notes.py`.

## 42. Knowing himself (2026-12-08, owner asked "can bozo be conscious", then yes to making him seem more self-aware)

He can't be conscious: he is rules, numbers and a memory, and the site says so. `robot/mirror.py` lets him
look at himself with the same plain rules, the way a child slowly notices what they are like. It builds on
what was already there (mood shifts, habits, character sheet, diary, notebook, dreams) without repeating it.

* **Noticing his feelings.** Every step he adds his awake minutes to a mood record per part of the day, plus
  whether someone came and whether a storm blew. From 7 days of record (window 14 days) he notices patterns:
  the same mood at the same time of day on 6 days ("I get lonely in the evenings"), visits vs quiet days,
  storms, his usual mood, pride after lessons, steady or bumpy days. One line per group; a line with no
  evidence for 21 nights is let go.
* **Wondering what he is.** Nine questions ("what am I?", "do I really feel things, or do my numbers just go
  up and down?", "am I still the same robot after a repair?", ...). Each comes up only after something real
  (a repair, a forgotten memory, a correction, his dreams) and its answer grows at most every 21 days.
  Every answer is honest: he is a program; he never says he is conscious, alive or a person (tested).
* **Notes to himself.** He writes one when he thinks something new about himself, and sometimes on quiet
  nights when a pattern showed again. In his own spelling (reading level). Not his diary (for Earth) and
  not his notebook (about his day).
* **How he has changed.** A weekly look at himself (memories, what he does most, usual mood, fears, reading,
  habits). From week 4 he compares with himself four weeks ago ("a month ago I remembered 12 things. now I
  remember 40."). The page shows "then and now": his first look next to his latest.

Pace (owner's slow-growth rule): nothing before day 3, at most one new thought every 4 nights. A Bozo who
was already running starts on update day. Simulated year at 10 visitors/day: 8 questions by about month
six, answers settled over months, changes keep coming. Words only: nothing here changes needs, memories,
fuel or progress, and no model is used.

Shown on the brain page (new "Himself" lobe and "Knowing himself" card), one line in the Him tab, his
thought bubble while pondering or sky-watching (15%), and in chat ("how have you changed?", "tell me about
yourself"; "are you conscious?" gets the honest answer first, then his own current answer).

## 43. His brain engine (2026-12-08, owner asked "can we give Bozo a brain engine", then chose "a thinking core (rules)")
`robot/brain.py` joins his separate parts up so he seems to think. Plain rules, no model, numbers in `config.py`
under "His brain engine". Shown on the brain page as **Thinking** (`/mind#think`).

**What's on his mind.** Up to 5 things he is thinking about now: a lesson that just arrived, the memory a
thought led to, someone who came by, his open question, a worry (battery under 25, loneliness over 70, muddle
over 65, curiosity over 80, a dust storm). Each fades to half in 3 hours unless it comes back. Half the time the
topic of his thought bubble is the memory at the front of his mind.

**A web of memories.** When a memory is on his racks it is linked to the 2 most alike (shared content words,
or the same kind of thing from the drawing word list: "they're both animals"), or else to what he learned just
before it the same day. An older Bozo links what he already knew 6 memories per half hour. Dreams strengthen the
link between the two memories they mixed. Links start at 0.3, get +0.05 each time he follows one, halve after
60 unused days and go below 0.05; at most 8 per memory and 800 in all. He only links things he already knows,
so the web never makes him know more.

**Trains of thought.** Pondering follows a link from the memory on his mind (weighted by strength, not straight
back, not to a memory with the same topic): "dogs... that reminds me of whales." When he finishes, the memory he
was reminded of gets the usual recall boost (as pondering always gave a random memory) and goes to the front of
his mind. One "X reminded me of Y" line in his log at most every 6 hours. With no links he recalls a random
memory as before.

**Learning from experience.** After each choice (not sleep, charging, hiding from storms, lesson work, or when a
visitor came during it) he compares his loneliness, curiosity and muddle per hour before and after, and moves
his estimate 4% of the way toward it, starting from "no idea". After 12 tries per action, from his second week,
when a feeling is over 55 he leans toward what helps it most compared with his other choices: at most +0.1 (a
habit is +0.12), one reason per action. The reason shows as "he has learned it helps when he feels lonely". Every
5 nights at most he says one new thing he learned ("I've noticed watching the sky for Earth helps when I'm
lonely"), up to 8; one that stops being true he lets go. Simulation: 90 days, 4 things learned; a year, 6; the
action mix is the same as without the lean (within a percent). None of it changes fuel, verdicts or progress.
