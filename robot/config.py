"""All tunable numbers in one place.

Tuning was done with sim.py (see docs/DESIGN.md). After changing anything in
NEEDS / ACTIONS, re-run `python3 sim.py --days 60` and check the action mix,
the mood mix and that no need sits pinned at 0 or 100.

Environment variables override the few settings that differ per machine.
None of them can speed up the robot: he always lives on the real clock.
"""
import os

VERSION = "0.1"

# ------------------------------------------------------------------ runtime
PORT = int(os.environ.get("PORT", 8000))
DB_PATH = os.environ.get("BOZO_DB", "robot.db")
BACKUP_DIR = os.environ.get("BOZO_BACKUPS", "backups")
LOOP_SECONDS = 20          # how often the server checks the clock (not his speed)
TIMEZONE_OFFSET_HOURS = None  # None = the computer's local time zone

# ------------------------------------------------------------------ the clock
WORKBENCH = 10            # lessons he works on at once; more wait in line
WORK_MINUTES = (2, 4)     # time to draw and rack one lesson
MAX_LINE = 500            # beyond this, lessons wait for his normal sorting
WORK_MIN_BATTERY = 10     # below this he charges first
STEP_MINUTES = 1           # one engine step = one real minute
CATCHUP_CHUNK_MIN = 10     # after downtime, replay in 10 minute chunks
CATCHUP_DETAIL_DAYS = 30   # beyond this, one coarse jump
NIGHT_START_HOUR = 22      # local time
NIGHT_END_HOUR = 6
DAYLIGHT = (7, 19)         # hours when his solar panel works

# ------------------------------------------------------------------ needs
# per real minute while not overridden by the action's own effects
NEEDS = ("battery", "curiosity", "confusion", "loneliness")
PASSIVE = {
    "battery": -0.12,      # everything costs power
    "curiosity": 0.06,
    "confusion": -0.012,   # confusion settles slowly on its own
    "loneliness": 0.07,
}

# action: duration range in minutes, effects per minute, and when it is allowed
ACTIONS = {
    "recharge":   {"dur": (40, 120), "fx": {"battery": 0.75, "curiosity": -0.01}, "day_only": True},
    "sleep":      {"dur": (90, 240), "fx": {"battery": 0.06, "confusion": -0.05, "curiosity": -0.05, "loneliness": -0.03}},
    "sort_racks": {"dur": (15, 40),  "fx": {"confusion": -0.35, "curiosity": -0.03, "battery": -0.02}},
    "draw":       {"dur": (20, 50),  "fx": {"curiosity": -0.15, "confusion": -0.05, "loneliness": -0.01, "battery": -0.03}},
    "research":   {"dur": (10, 30),  "fx": {"curiosity": -0.35, "confusion": -0.08, "battery": -0.05}},
    "ponder":     {"dur": (10, 30),  "fx": {"confusion": -0.2, "curiosity": -0.06}},
    "wander":     {"dur": (15, 45),  "fx": {"curiosity": -0.3, "battery": -0.06, "loneliness": 0.01}},
    "watch_sky":  {"dur": (10, 40),  "fx": {"loneliness": -0.12, "curiosity": -0.05}},
    "tinker":     {"dur": (15, 40),  "fx": {"curiosity": -0.12, "battery": -0.03, "confusion": -0.04}},
    # his own computer: reading Wikipedia for fun, following links (robot/computer.py)
    "browse":     {"dur": (15, 40),  "fx": {"curiosity": -0.3, "confusion": -0.02, "loneliness": -0.01, "battery": -0.05}},
    # a coffee run to the Tim Bolts kiosk (robot/cafe.py): warm oil and a chatty speaker
    "cafe":       {"dur": (15, 30),  "fx": {"battery": 0.25, "loneliness": -0.15, "curiosity": -0.02}},
}

# questions he asks visitors (robot/questions.py)
QUESTION_HOURS = 10        # after this long unanswered he may wonder about something else
QUESTION_PAUSE_MIN = 30   # after an answer he thinks about it this long before asking again
ANSWER_FX = {"curiosity": -12, "loneliness": -6}   # how good an answer feels (no extra fuel)

# body: wear, spare parts, self-repair, glitches (robot/body.py)
WEAR_PER_MIN = 0.004       # about 6 points a day just from age
WEAR_SAND_PER_MIN = 0.012  # extra while wandering the dunes
WEAR_STORM_PER_MIN = 0.002 # extra in a dust storm (x storm strength)
REPAIRS_SLOW_WEAR = 0.15   # hidden repairs level slows wear: rate / (1 + 0.15 x level)
WEAR_BATTERY_COST = 0.03   # extra battery per minute at wear 100
PART_FIND_CHANCE = 0.3     # chance a finished wander turns up a spare part
MAX_PARTS = 6
REPAIR_FIX = 22            # wear removed by fixing something with one part
REPAIR_FROM = 35           # he only spends a part when wear is above this
GLITCH_BATTERY = 45        # glitches start below this battery
GLITCH_LOW_BATTERY = 0.05  # chance per minute at battery 0
GLITCH_WEAR = 60           # ... and above this wear
GLITCH_WORN = 0.008        # chance per minute at wear 100
GLITCH_MINUTES = (1, 3)
GLITCH_COOLDOWN_MIN = 30   # at least this long between glitches
GLITCH_EVENT_HOURS = 3     # log a glitch in the event list at most this often

# what a visit does to his needs
VISIT_FX = {"loneliness": -7, "curiosity": -5}
VERDICT_FX = {
    "confirmed": {"confusion": -4},
    "partly": {"confusion": 4},
    "unclear": {"confusion": 6},
    "contradicted": {"confusion": 18},
    "uncheckable": {"confusion": 1},
    "unverified": {"confusion": 2},
}

# ------------------------------------------------------------------ memory
HALF_LIFE_DAYS = {
    # slowed down 2026-12-02 at the owner's request (was 60/20/12/10/5/90/7/10)
    "fact": 180, "partly": 60, "unclear": 30, "unverified": 20, "hearsay": 14,
    "correction": 270, "belief": 14, "dream": 21, "puzzle": 2,
}
FORGET_BELOW = 0.08        # strength under this = forgotten
FADE_DAYS = 3              # a forgotten rack fades out over this many days
RECALL_BOOST = 0.35        # strength added when he recalls a memory (max 1.0)
# Consolidation: each time a memory is refreshed its half-life grows, so things
# he keeps coming back to (or many people confirm) become core memories.
CONSOLIDATE_SELF = 1.25    # half-life x this when he recalls it himself
CONSOLIDATE_TAUGHT = 1.6   # half-life x this when a visitor teaches it again
CONSOLIDATE_MAX = 25.0     # never more than 25 x the starting half-life
CORE_MEMORY_AT = 8.0       # at this multiple a memory counts as a core memory

# ------------------------------------------------------------------ teaching and safety
MAX_LESSON_CHARS = 280
MAX_NAME_CHARS = 24
PER_VISITOR_PER_MINUTE = 3
PER_VISITOR_PER_DAY = 30
GLOBAL_LESSONS_PER_DAY = 2000
CHAT_PER_MINUTE = 8       # chat messages (facts in chat also count as lessons)
CHAT_PER_DAY = 200
NEAR_DUPLICATE_JACCARD = 0.6

# ------------------------------------------------------------------ research
USER_AGENT = "BozoLostRobot/%s (https://github.com/vanzdub/Bozo) python-urllib" % VERSION
LOOKUPS_PER_HOUR = 150
LOOKUPS_PER_DAY = 1000
CACHE_OK_DAYS = 30
CACHE_FAIL_DAYS = 1
RETRY_MINUTES = (1, 5, 30, 120, 720, 1440)
SUMMARY_MAX_CHARS = 1200
RESEARCH_PER_TICK = 2      # queue items handled each loop

# ------------------------------------------------------------------ optional AI (Gemini)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
GEMINI_MODEL_SET = bool(os.environ.get("GEMINI_MODEL"))   # if you chose one, never switch it
LLM_DAILY_CAP = int(os.environ.get("BOZO_LLM_DAILY_CAP", 200))
LLM_SPEECH_SHARE = 0.25    # at most this share of the cap goes to speech
LLM_THOUGHT_EVERY_MIN = 45
LLM_CHAT_SHARE = 0.35    # at most this share of the cap goes to chat replies
LLM_REPLY_SHARE = 0.5     # chance a finished fact-check reply is reworded by the AI (still capped)

# ------------------------------------------------------------------ fuel (hidden progress)
VERDICT_WEIGHT = {
    "confirmed": 1.0, "partly": 0.4, "unclear": 0.15, "unverified": 0.1,
    "uncheckable": 0.02, "contradicted": 0.0, "belief": 0.0,
}
CORRECTION_BONUS = 1.5
CONNECT_BONUS = 1.3
CONTRIBUTOR_DAILY_CAP = 2.0    # soft cap in lesson-equivalents per person per day
DIVERSITY_BONUS = 0.15         # x (1 + 0.15 * log2(distinct teachers today))
STOCKS = ("power", "antenna", "signal", "repairs", "navigation")
STOCK_SCALE = 25.0             # level = log2(1 + stock / STOCK_SCALE)
FORGET_DRAIN_PER_DAY = 0.01    # at most 1 % of a stock drains per day

# topic words that route fuel into a stock (everything also feeds all stocks a bit)
STOCK_TOPICS = {
    "navigation": "planet star moon sun orbit space astronomy galaxy map country city river ocean continent mountain geography compass earth mars",
    "power": "electricity energy battery power physics atom engine fuel solar light heat machine",
    "signal": "music song language word radio sound voice letter book poem singer band instrument communication",
    "repairs": "tool metal robot computer build engineering chemistry material wheel motor wire",
    "antenna": "weather wind rain cloud animal plant tree bird history people family food sport",
}

# ------------------------------------------------------------------ warehouse
STRUCTURES = [            # (active racks needed, name). Very high on purpose.
    (5000, "server room"),
    (20000, "terminal"),
    (100000, "data center"),
]
RACKS_PAGE = 12

# ------------------------------------------------------------------ Mars (robot/mars.py)
# "earth": day and night follow your computer's clock (the default the owner chose).
# "mars": day and night follow a real Mars sol (24 h 39 min 35 s) at his spot.
DAY_CLOCK = os.environ.get("BOZO_DAY", "earth")
MARS_LONGITUDE_EAST = float(os.environ.get("BOZO_MARS_LONGITUDE", "0"))  # where on Mars he is stranded
CONJUNCTION_DEG = 2.0      # approx: Mars this close to the Sun (seen from Earth) = no signal
STORM_HUNKER = 0.05        # in a storm, sleeping saves extra power (like rovers hunkering down)
STORM_MIN_SOLAR = 0.3      # even the worst storm lets a little light through
# kind: (on average every N days, lasts days (min, max), strength (min, max)); tuned for story
STORMS = {
    "global": (1500, (30, 70), (0.8, 0.9)),
    "regional": (120, (6, 18), (0.5, 0.7)),
    "local": (18, (1, 3), (0.25, 0.45)),
}

# ------------------------------------------------------------------ his mind (added 2026-12-03, Pino-inspired ideas)
# Wants (robot/wants.py): things he asks for, each caused by something real that happened.
MAX_OPEN_WANTS = 5
WANT_LET_GO_DAYS = 30      # an open want nobody granted: he lets it go after this long
WANT_AGAIN_DAYS = 30       # after letting go he may wish for the same thing again after this long
GRANT_FX = {"loneliness": -15, "curiosity": -5}   # being given something he wanted (no fuel)

# Belongings (robot/belongings.py, added 2026-12-03 at the owner's request): a granted want
# becomes an object in his world, with one small effect on one of his own activities.
# Multipliers on an action's per-minute effects (1.15 = 15% stronger). Set any to 1.0 to switch it off.
ADMIRE_MIN = 10            # after a gift arrives he goes to look at it for this long (3D only)
PANEL_COVER_STORM = 1.25   # charging in a dust storm
BIG_BATTERY_DRAIN = 0.9    # all battery drain (actions and the always-on drift)
PARTS_BOX_PARTS = 3        # spare parts that come in the box (once)
OIL_WEAR = 0.85            # wear per minute
COMPANY_LONELY = 0.9       # loneliness creeping up
DICTIONARY_PONDER = 1.15   # confusion cleared while pondering
SECOND_BENCH_SORT = 1.1    # confusion cleared while sorting lessons
LAMP_NIGHT_SORT = 1.15     # ... and again at night with the lamp
TELESCOPE_SKY = 1.15       # loneliness eased while watching the sky
RADIO_TINKER = -0.03       # extra loneliness eased per minute of tinkering
BOOK_BROWSE = 0.04         # curiosity satisfied while browsing, per book ...
BOOKS_MAX = 3              # ... counting at most this many books
BOOKS_KEEP = 8             # he keeps this many books on his desk (older ones go back in the box)
SHELF_EXTRA = 10           # more room on his shelf for found things

# Habits (robot/habits.py): learned from repetition, plain rules.
HABIT_MIN_MINUTES = 20     # minutes of an action in one time slot that count as "did it that day"
HABIT_DAYS = 6             # ... on this many days ...
HABIT_WINDOW_DAYS = 14     # ... within this many days = a habit
HABIT_FORGET_DAYS = 21     # no evidence for this long = he lets the habit go
MAX_HABITS = 6
HABIT_BONUS = 0.12         # small pull toward the habit at its time of day

# Salvage (robot/salvage.py): small objects visitors leave for him to find.
SALVAGE_PER_VISITOR_PER_DAY = 3
SALVAGE_PER_DAY = 300
SALVAGE_MAX_WAITING = 60   # objects lying around unfound at once
SALVAGE_FIND_CHANCE = 0.5  # chance a finished action at that place turns one up
SALVAGE_LOST_DAYS = 30     # unfound this long: the sand covers it
HOARD_MAX = 20
SALVAGE_FIND_FX = {"loneliness": -4, "curiosity": -3}

# Mood shifts (robot/moods.py)
MOOD_HOLD_MIN = 10         # a new mood must last this long to count as a shift
MOOD_EVENTS_PER_HOUR = 3   # log at most this many shifts an hour

# Beliefs (robot/beliefs.py): what he believes about his world, 0..1, re-checked each night.
BELIEF_STEP = 0.3          # each night sureness moves this share of the way toward what the evidence says
BELIEF_MIN_AGE_DAYS = 2    # he doesn't judge anything in his first days
BELIEF_MIN_LESSONS = 3     # beliefs about lessons and memory need at least this much evidence
BELIEF_SAY_MARGIN = 0.04   # he only says he changed his mind once he is clearly past the line between two words
BELIEF_HISTORY = 30        # nights of sureness kept for the little line on the brain page

# AI action choice (robot/planner.py). Rules offer a menu; the AI may pick 1-3 moves from it.
MENU_MARGIN = 0.5          # the menu holds actions scoring within this much of the best rule score
MENU_SIZE = 4
PLAN_MAX_MOVES = 3
PLAN_EXPIRES_MIN = 180     # an unused plan goes stale
PLAN_AHEAD_MIN = 3         # ask for a plan when his current action has this many minutes left
LLM_ACT_EVERY_MIN = 20     # at most one action-choice call this often
LLM_ACT_SHARE = 0.3        # at most this share of the daily cap goes to choosing actions

# His own computer (robot/computer.py, added 2026-12-03 at the owner's request).
# Wikipedia only (owner's choice 2026-12-03): search + page summary + the article links on it.
BROWSE_PAGE_EVERY_MIN = 4  # he reads one page, then maybe clicks a link, about this often
BROWSE_PAGES_PER_SESSION = 6
BROWSE_PAGES_PER_DAY = 40  # his own cap (lookups also count toward LOOKUPS_PER_DAY)
BROWSE_MIN_BATTERY = 15    # below this he won't sit at the computer
BROWSE_CACHE_DAYS = 30
BROWSE_REMIND_FX = {"confusion": -2}   # reading about something he was taught helps it make sense
# His research rack (robot/sketches.py, added 2026-12-04 at the owner's request): after a reading
# session he picks the page he liked best and later draws it at his easel for his own rack.
SKETCH_QUEUE = 3           # pages he means to draw, at most (older wishes drop off)
SKETCH_CHANCE = 0.5        # not every session has a page he wants to draw
SKETCH_DRAW_PULL = 0.05    # a page waiting to be drawn makes his easel a little more tempting
SKETCHES_KEEP = 120        # drawings kept in his folder; the rack shows the newest RESEARCH_RACK_SLOTS
RESEARCH_RACK_SLOTS = 12
STARTER_TOPICS = ["Mars", "Earth", "robot", "circus", "juggling", "song", "joke", "Sun", "Moon", "dust storm",
                  "solar panel", "radio", "theatre", "music box", "Olympus Mons", "rover", "clown", "puppet"]

# ------------------------------------------------------------------ Pino-inspired, part 2 (added 2026-12-03 at the owner's request)
# None of these earn fuel or show progress. They are plain rules and work with no key.

# Pip, his little scrap drone (robot/pet.py). Its own needs, 0..100, per minute.
PET_NAME = "Pip"
PET_CHARGE_FLY = -0.12     # charge used while flying about
PET_CHARGE_SUN = 0.6       # charge gained resting on the solar panel in daylight
PET_CHARGE_NAP = 0.3       # charge gained napping on Bozo's dock
PET_DUST_SCOUT = 0.08      # dust picked up scouting the dunes
PET_DUST_STORM = 0.04      # ... and in a dust storm (x storm strength)
PET_DUST_AIR = 0.005       # a little dust always settles
PET_CLEAN = -1.5           # Bozo cleans Pip while he tinkers (when Pip is dusty)
PET_CLEAN_FROM = 30        # dust above this: Bozo notices and cleans
PET_ZOOM = 0.08            # wanting to zoom about grows by itself
PET_ZOOM_PLAY = -0.6       # playing uses it up
PET_ZOOM_SCOUT = -0.4      # so does scouting
PET_MINUTES = (10, 40)     # how long Pip keeps doing one thing
PET_COMFORT = -0.02        # Bozo's loneliness per minute while Pip keeps him company or plays near him
PET_FETCH_CHANCE = 0.3     # a scouting trip may bring back something a visitor left in the dunes
PET_LOG_KEEP = 30          # Pip's nightly log lines kept

# Promises to visitors (robot/promises.py): "I'll look that up for you".
PROMISES_PER_VISITOR = 2   # open promises to one visitor at a time
PROMISES_MAX_OPEN = 10     # open promises in all
PROMISE_DROP_DAYS = 7      # not kept in this long: he says sorry and lets it go
PROMISE_TELL_DAYS = 30     # a kept promise waits this long for the visitor to come back
PROMISE_BROWSE_PULL = 0.08 # an open promise makes his computer a little more tempting

# Familiar faces (robot/faces.py). Days on which the same (hashed) visitor did something.
FAMILIAR_DAYS = 3          # a familiar face
OLD_FRIEND_DAYS = 10       # an old friend
FAMILIAR_SALVAGE_PER_DAY = 5   # familiar faces may leave this many things a day

# What's on (robot/whatson.py): small scheduled happenings in his world.
WHATSON_CHANCE = 0.45      # chance a day has something on (about 3 a week)
WHATSON_SEED = "bozo-whats-on"

# Weekly letter (robot/letter.py): every 7 nights. Shown on the site only, never emailed.
LETTER_EVERY_NIGHTS = 7
LETTER_MAX_CHARS = 1400

# Character sheet (robot/character.py): lines he writes about himself from his habits.
CHARACTER_MIN_DAYS = 7     # he doesn't judge himself in his first week
CHARACTER_WINDOW_DAYS = 14 # evidence from this many days
CHARACTER_FORGET_NIGHTS = 30   # a line with no evidence for this long is crossed out
CHARACTER_MAX_LINES = 8

# ------------------------------------------------------------------ Tim Bolts (robot/cafe.py, added 2026-12-04 at the owner's request)
# An original parody coffee kiosk at the edge of his base. Research earns coins; coffee runs spend them.
# Coins are pocket money only: never fuel, never progress.
COINS_RESEARCH = 2         # coins for a finished stint of looking things up at his terminal
COINS_BROWSE = 1           # coins for a finished reading session on his own computer ...
COINS_PAGES_MAX = 2        # ... plus one per two pages read, at most this many
COINS_PER_DAY = 8          # he can earn at most this many coins a day
COINS_MAX = 30             # his card holds at most this many
COFFEE_PRICE = 3           # a double-double oil
SNACK_PRICE = 2            # a box of Bolt Bits
SNACK_CHANCE = 0.5         # with coins to spare, he gets Bolt Bits too about half the time
COFFEE_FX = {"battery": 6, "loneliness": -6}     # the first warm sip
SNACK_FX = {"battery": 3, "loneliness": -3, "curiosity": -2}
CAFE_HOURS = (7, 21)       # the kiosk's opening hours (his local time)
CAFE_VISITS_PER_DAY = 2
CAFE_MIN_BATTERY = 8       # below this he can't roll that far
CAFE_PULL_BATTERY = 0.5    # how much a low battery pulls him toward a coffee
CAFE_PULL_LONELY = 0.35    # how much loneliness does
CAFE_CRAVE_HOURS = 20      # no coffee for this long: he starts to crave one ...
CAFE_CRAVE = 0.12          # ... this much
CAFE_SAVE_PULL = 0.06      # with an empty card, reading and research pull this much harder
