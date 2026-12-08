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
    # his greenhouse hobby (robot/garden.py): watering, planting, talking to the plants
    "garden":     {"dur": (15, 35),  "fx": {"curiosity": -0.12, "confusion": -0.1, "loneliness": -0.05, "battery": -0.03}},
    # rolling over the ridge to visit his neighbour (robot/neighbour.py)
    "visit":      {"dur": (25, 60),  "fx": {"loneliness": -0.25, "curiosity": -0.08, "battery": -0.06}},
    # a service at Sprocket's Fix-It Booth (robot/fixit.py), paid with Bolt coins
    "repair_shop": {"dur": (20, 40), "fx": {"curiosity": -0.05, "loneliness": -0.05, "battery": 0.1}},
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
CHARACTER_MAX_LINES = 10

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

# ------------------------------------------------------------------ More alive, part 3 (added 2026-12-04 at the owner's request)
# Weather and seasons, dreams told in the morning, a garden, wear and repair by part, a neighbour,
# little habits. All plain rules, all work with no key; none earns fuel, memories or progress.

# Weather and seasons (robot/weather.py). Real Mars seasons from the solar longitude (Ls); the day's
# weather comes from a hash of the date and the season, so it is the same for everyone and can't be moved.
MARS_LATITUDE = float(os.environ.get("BOZO_MARS_LATITUDE", "-40"))   # south of the equator: seasons follow that half
WEATHER_SEED = "bozo-weather"
SEASON_DAYLIGHT = {"summer": (6.5, 19.5), "spring": (7, 19), "autumn": (7, 19), "winter": (7.5, 18.5)}
SKY_SOLAR = {"clear": 1.0, "hazy": 0.9, "clouds": 0.85, "windy": 0.92}   # share of sunlight reaching his panel
FOG_SOLAR = 0.8            # ... while the morning ice fog lasts
FOG_UNTIL = 10             # morning fog and frost burn off by this hour ...
FROST_UNTIL = 12           # ... frost (and his frostbot) sublimate by this one
COLD_NIGHT_DRAIN = 0.006   # extra battery per minute on the coldest nights (x how cold, 0..1)
GLOOM_LONELY = 0.008       # extra loneliness per minute on a grey day of ice clouds
STAY_IN = 0.15             # fog, wind or flurries: outdoor moves score this much lower ...
STAY_IN_INDOOR = 0.05      # ... and indoor ones this much higher
FROST_PLAY = 0.25          # frost on the ground: he wants to go out and build a frostbot
FROSTBOT_FX = {"loneliness": -6, "curiosity": -5}
SUNSET_MIN = 40            # the sunset lasts this long, at the end of his daylight
SUNSET_PULL = 0.3          # a clear sunset pulls him to his sky-watching spot ...
SUNSET_SKY = 1.25          # ... and watching it eases loneliness this much more
STORM_SEASON = {"spring": 1.6, "summer": 1.6, "autumn": 0.5, "winter": 0.5}   # dust storm odds (south: spring/summer)

# Dreams (robot/dreams.py): made from that day's memories, told the next morning.
DREAM_DAY_HOURS = 30       # memories made or recalled this recently count as "today's"
DREAM_TELL_UNTIL = 14      # he tells visitors about last night's dream until this hour
DREAMS_KEEP = 14           # dreams kept in his dream journal (state)

# His garden (robot/garden.py): a little greenhouse he built from spare panel glass.
GARDEN_POTS_START = 2      # pots at the start; one more for every GARDEN_POT_SKILL of skill ...
GARDEN_POT_SKILL = 20
GARDEN_POTS_MAX = 6        # ... up to this many
GARDEN_SEEDS_START = 6
GARDEN_SEEDS_MAX = 20
GARDEN_WATER_DRY = -0.028  # water per minute (a full pot dries out in about 2.5 days)
GARDEN_WATERING = 3.0      # water added per minute while he tends them
GARDEN_THIRSTY = 35        # below this a plant wants water; below GARDEN_WILT it starts to wilt
GARDEN_WILT = 10
GARDEN_WILT_RATE = 0.02    # health lost per minute while wilting (about 29 a day)
GARDEN_RECOVER = 0.01      # health regained per minute when well watered
GARDEN_SKILL = 0.012       # skill gained per minute of gardening (0..100)
GARDEN_BLOOM_DAYS = 5      # days in flower before he picks it and saves the seeds
GARDEN_SEASON = {"summer": 1.2, "spring": 1.0, "autumn": 0.85, "winter": 0.6}   # growth under glass
GARDEN_STORM_SLOW = 0.5    # growth x (1 - this x storm strength)

# The greenhouse as a working facility (robot/greenhouse.py): the machines that keep it alive.
GH_PRESSURE = 70.0         # kPa inside (Earth's sea level is 101; Mars outside is under 1)
GH_PRESSURE_LOW = 55.0     # an alarm below this
GH_COLD = 8.0              # an alarm below this many degrees C inside
GH_SOLAR = 2.0             # power from clean panels in full sun (the units of GH_BASE_LOAD)
GH_BASE_LOAD = 0.15        # fans, pumps and sensors; the heater takes 0.6, lights 0.35, oxygen maker 0.25
GH_BATTERY = 16.0          # battery size: 1 unit of power for 1 minute is 1/GH_BATTERY %
GH_FUEL_CELL = 0.9         # backup power from the fuel cell when the battery is nearly flat
GH_DUST = 0.004            # dust on the panels per minute (plus more in storms); he brushes them off
GH_TANK = 250.0            # litres in the water tank
GH_HOPPER = 80.0           # kg of ice in the melter's hopper
GH_LAMP_LIGHT = 0.45       # growth under grow lights compared with sunlight
GH_WEAR = 0.002           # machine wear per running minute (0..100): about 3 a day
GH_FAULT = 0.00004         # fault chance per running minute, x (0.3 + 1.7 x wear)
GH_FIX_WEAR = 45           # fixing a fault takes this much wear off
GH_SERVICE = 30            # his gauge rounds service the most worn working machine this much
GH_NIGHT_CALL = 3.0        # the garden score for a night emergency (freezing, losing pressure)

# Wear and repair by part (robot/body.py, robot/fixit.py). `wear` stays as his overall condition.
REPAIR_FIX_PART = 60       # a spare part fixes the worst part this much ...
REPAIR_FIX_ALL = 12        # ... and, while he has the panels open, every part a little
OIL_FIX = 10               # oiling a squeaky joint at his bench (no part needed)
OIL_FROM = 45              # a joint squeaks from this wear on
FROST_RUST = 0.004         # extra wear on his plates per minute on frosty mornings (frost and metal)
SHOP_NAME = "Sprocket's Fix-It Booth"
SHOP_PRICE = 5             # Bolt coins for a service
SHOP_FIX_PART = 70         # the booth fixes the worst part this much ...
SHOP_FIX_ALL = 20          # ... and tunes up every part this much
SHOP_HOURS = (9, 17)
SHOP_FROM = 42             # he only goes when a part is this worn
SHOP_PULL = 1.2            # how much a worn part pulls him there (x how worn past SHOP_FROM)
SHOP_EVERY_DAYS = 3        # at most one service this often

# His neighbour (robot/neighbour.py): an old weather-station robot over the ridge.
NEIGHBOUR_NAME = "Nimbus"
NEIGHBOUR_MEET_DAY = 2     # she first rolls over the ridge on about this day
NEIGHBOUR_VISIT_CHANCE = 0.35   # chance per day she comes to see him (more as they get friendly)
NEIGHBOUR_VISIT_MIN = (20, 50)
NEIGHBOUR_COMFORT = -0.12  # his loneliness per minute while she is over
NEIGHBOUR_ARGUE = 0.2      # chance a visit (either way) turns into an argument (x her grumpiness)
NEIGHBOUR_ARGUE_FX = {"confusion": 4, "loneliness": -2}
NEIGHBOUR_FRIEND_VISIT = 2 # friendship (0..100) gained by a visit ...
NEIGHBOUR_FRIEND_ARGUE = -6   # ... lost in an argument ...
NEIGHBOUR_FRIEND_MAKEUP = 8   # ... and gained making up afterwards
NEIGHBOUR_FRIEND_DRIFT = -0.5 # a day without seeing each other
NEIGHBOUR_HELP_FROM = 45   # she tightens his worst part on a visit if it is this worn ...
NEIGHBOUR_HELP_FIX = 10    # ... by this much
VISIT_PULL_LONELY = 0.7    # how much loneliness pulls him over the ridge
VISIT_PULL_FRIEND = 0.35   # ... and friendship
VISIT_PER_DAY = 1

# Little habits (robot/quirks.py): mannerisms he picks up on his own, favourite spots and a morning routine.
QUIRK_CHANCE = 0.02        # chance per minute he does a fitting little thing (x3 once it's his)
QUIRK_MIN = (1, 3)         # it lasts this long (3D and the thought bubble)
QUIRK_DAYS = 5             # done on this many days ...
QUIRK_WINDOW_DAYS = 14     # ... within this many = he has picked it up
QUIRK_FORGET_DAYS = 21
FAV_DECAY = 0.9            # each night his happy minutes per place fade by this
FAV_MIN = 300              # happy minutes before a place can be his favourite
FAV_PULL = 0.04            # a favourite spot pulls a little
ROUTINE_DAYS = 5           # the same first thing on this many of the last 7 mornings = a routine
ROUTINE_PULL = 0.15        # pull toward it at his first choice of the morning

# ------------------------------------------------------------------ Twenty more things (added 2026-12-06 at the owner's request)
# Him (1-10) and his world (11-20). All plain rules, all work with no key; none earns fuel, adds lesson
# memories, changes verdicts or shows progress toward home. The owner's rule: everything grows SLOWLY,
# over days and weeks, with daily caps, so he never "becomes superman in one day".
# The new actions (shelter, explore, workshop, market) join ACTIONS here:
ACTIONS.update({
    # hiding from a big dust storm in the back of the warehouse (robot/fears.py)
    "shelter":  {"dur": (30, 90), "fx": {"battery": 0.02, "curiosity": 0.02, "confusion": -0.02}},
    # a trip to one of the far places: the crater, the caves, the old crashed probe (robot/places.py)
    "explore":  {"dur": (40, 90), "fx": {"curiosity": -0.35, "battery": -0.08, "loneliness": 0.01}},
    # working on a building project at his workshop (robot/workshop.py)
    "workshop": {"dur": (25, 60), "fx": {"curiosity": -0.12, "confusion": -0.08, "loneliness": -0.02, "battery": -0.05}},
    # market day: robots come by to trade (robot/market.py)
    "market":   {"dur": (30, 60), "fx": {"loneliness": -0.25, "curiosity": -0.15, "battery": -0.02}},
})

# 1. Asking about lessons he isn't sure of (robot/asking.py). Answers never change a verdict or fuel.
CHECK_ASK_CHANCE = 0.35    # chance he asks a visitor about a shaky lesson when he could ask something back
CHECK_AGAIN_HOURS = 6      # he asks about the same lesson at most this often
CHECK_KEEP = 40            # shaky lessons he keeps answers for

# 3. Collections (robot/collection.py): rocks, bolts and seeds on a shelf.
COLLECT_CHANCE = {"wander": 0.25, "explore": 0.45, "garden": 0.08, "tinker": 0.06}
COLLECT_PER_DAY = 1        # at most this many new finds a day
SHELF_MAX = 24             # beyond this he lets the dullest one go
NICKNAME_THING_DAYS = 3    # a find gets a nickname after this many days on the shelf

# 4. Fears and comforts (robot/fears.py).
FEAR_START = {"storms": 75.0, "dark": 55.0}
FEAR_MIN = 15.0            # he gets braver, never fearless
FEAR_BRAVER = 1.5          # fear lost each time he gets through a scary spell
FEAR_SCARED_FROM = 30.0    # below this a fear no longer scares him
COMFORT_FX = -0.06         # loneliness per minute while he holds his comfort thing
SCARED_FX = {"loneliness": 0.04, "confusion": 0.02}   # per minute while scared and nothing to hold
SHELTER_FROM = 0.45        # a storm this strong sends him to shelter (with his fear)
SHELTER_PULL = 2.2

# 5. Birthdays (robot/birthdays.py).
FOUND_DAY_FX = {"loneliness": -15, "curiosity": -5}
SOL_MILESTONES = (10, 50, 100, 200, 365, 500, 668, 1000)   # sols on Mars he notices (668 = one Mars year)

# 6-7. Diary lines and learning to read (robot/reading.py).
READ_LEVELS = 10           # reading level 0..10, shown only as words
READ_STEP_DAYS = 10        # it can go up at most one step this often, however much he is taught
READ_WORDS_FOR = (0, 10, 30, 60, 110, 180, 280, 420, 600, 850, 1200)   # distinct words he knows for each level

# 8. Bad days (robot/badday.py).
BAD_DAY_CHANCE = 0.07      # about one day in 14
BAD_DAY_FROM_DAY = 4       # never in his first days
CHEERS_NEEDED = 3          # kind words from visitors that lift it
BAD_DAY_ENDS = 20          # it wears off on its own by this hour

# 9. Upgrades visitors choose (robot/upgrades.py).
UPGRADE_FIRST_DAY = 10     # the first vote opens on this day ...
UPGRADE_EVERY_DAYS = 21    # ... then one more at most this often
UPGRADE_VOTE_DAYS = 4      # a vote stays open this long
UPGRADE_FX = {"wheels": 0.7, "solar_wings": 1.08, "dust_brush": 0.6, "antenna": 0.8}

# 10. Nicknames (robot/nicknames.py).
NICK_PIP_DAY = 7           # he gives Pip a nickname on about this day

# 11 + 19. His workshop and building projects (robot/workshop.py).
WORKSHOP_OPEN_DAY = 5      # he finds the old workshop on about this day
WORKSHOP_MIN_PER_DAY = 40  # at most this many minutes of project work count each day
WORKSHOP_HOURS = (8, 20)
WORKSHOP_PULL = 0.2

# 12. Nimbus visits you can see (robot/nimbus_talk.py).
NIMBUS_SCENES = 6          # visit transcripts kept
NIMBUS_TRADE_DAYS = 7      # they trade at most this often

# 13. Buried and found again (robot/buried.py).
BURY_CHANCE = 0.5          # chance a regional or bigger storm buries one thing
UNBURY_CHANCE = 0.3        # chance a wander or trip turns up something buried
OLD_FIND_CHANCE = 0.25     # chance a storm uncovers an old thing from before he came

# 14. The night sky (robot/stars.py).
STAR_CHANCE = 0.3          # chance a clear night at his sky spot gives a newly named star
STARS_MAX = 60
CONSTELLATION_EVERY = 5    # this many loose stars make a constellation

# 15. Mail by rocket (robot/mail.py).
MAIL_FIRST_DAY = 6
MAIL_GAP_DAYS = (9, 20)    # days between mail rockets
MAIL_KEEP = 20

# 16. A tiny pet beetle-bot (robot/beetle.py).
BEETLE_FROM_DAY = 8        # he can find it from this day
BEETLE_FIND_CHANCE = 0.08  # chance per finished wander or trip
BEETLE_HUNGER = 0.035      # hunger per minute (a full beetle is peckish after about a day)
BEETLE_COMFORT = -0.006    # his loneliness per minute while it is close and happy

# 17. Market day (robot/market.py).
MARKET_EVERY = 10          # about one day in this many, on a fixed calendar
MARKET_HOURS = (10, 16)
MARKET_PULL = 0.8
MARKET_TRADES = 2          # at most this many trades a market day

# 18. Places to explore (robot/places.py).
EXPLORE_FROM_DAY = 3
EXPLORE_MIN_BATTERY = 50
EXPLORE_PER_DAY = 1        # trips a day
EXPLORE_PULL = 0.25

# 20. Signals from home (robot/signals.py): a very slow mystery.
SIGNAL_FIRST_DAY = 14
SIGNAL_GAP_DAYS = 18       # at least this long between clues (14 with the radio tower or antenna)
SIGNAL_CHANCE = 0.25       # chance per clear night at his sky spot once a clue is due

# His own inventions (robot/inventions.py, 2026-12-07): ideas from what he knows, built at the workshop.
INV_LEVEL_GAP_DAYS = 18    # at least this long between steps up to a bigger kind of thing
INV_PRACTICE = 3           # things he must make of the kind he makes now before trying the next kind

# Knowing himself (robot/mirror.py, 2026-12-08): he notices his own moods, wonders what he is, writes notes to
# himself and remembers how he has changed. Slow on purpose: about one new thought about himself a few nights apart.
MIRROR_FIRST_DAY = 3       # his first question about himself, after a few days
MIRROR_NOTICE_FROM = 7     # nights of mood records before he notices patterns in his feelings
MIRROR_WINDOW_DAYS = 14    # evidence from this many days
MIRROR_SLOT_DAYS = 6       # the same mood at the same time of day on this many days = something he notices
MIRROR_FORGET_NIGHTS = 21  # something he noticed with no evidence for this long, he lets go
MIRROR_GAP_DAYS = 4        # at least this long between new thoughts about himself (noticing, wondering, answering, changing)
MIRROR_ANSWER_DAYS = 21    # his answer to one of his questions can change at most this often
MIRROR_SNAP_DAYS = 7       # he takes a look at himself once a week ...
MIRROR_CHANGE_DAYS = 28    # ... and compares with himself this long ago
MIRROR_MAX_NOTICED = 6
MIRROR_NOTES_KEEP = 40

# His brain engine (robot/brain.py, 2026-12-08): what's on his mind, a web of linked memories, learning what helps.
# Slow on purpose: learning starts after a week, needs many tries, and he says one new thing he learned every few days.
BRAIN_MIND_MAX = 5         # things on his mind at once
BRAIN_MIND_HALF_HOURS = 3  # something on his mind fades to half in this long unless it comes back
BRAIN_TOPIC_FROM_MIND = 0.5   # chance his thought bubble is about the memory on his mind
BRAIN_LINK_SCAN = 400      # memories compared when linking a new one
BRAIN_LINK_BATCH = 6      # memories linked per half hour (an older Bozo links what he already knew over a few days)
BRAIN_LINKS_PER_NEW = 2    # links a new memory gets to the ones most like it
BRAIN_LINKS_PER_MEMORY = 8
BRAIN_LINKS_MAX = 800
BRAIN_LINK_START = 0.3     # a new link's strength (0-1)
BRAIN_LINK_USE = 0.05      # a link he follows (or dreams along) gets this much stronger
BRAIN_LINK_HALF_DAYS = 60  # an unused link halves in this many days
BRAIN_LINK_DROP = 0.05     # below this a link is gone
BRAIN_CHAIN_KEEP = 12      # trains of thought kept for the brain page
BRAIN_CHAIN_EVENT_HOURS = 6   # at most one "X reminded me of Y" line in his log this often
BRAIN_LEARN_RATE = 0.04    # each try moves what he knows about an action this much of the way (slow)
BRAIN_LEARN_MIN = 12       # tries of an action before he trusts what he learned about it
BRAIN_LEARN_FROM_DAYS = 7  # days before learning from experience starts to steer him
BRAIN_PRESSING = 55        # a feeling this strong makes him lean toward what helps it
BRAIN_PULL = 0.1           # the most that lean adds to an action's score (a habit adds 0.12)
BRAIN_EDGE_SCALE = 8.0     # points per hour better than his other choices for the full lean
BRAIN_INSIGHT_EDGE = 4.0   # this much better (points per hour) and he notices it out loud
BRAIN_INSIGHT_GAP_DAYS = 5
BRAIN_INSIGHTS_MAX = 8
BRAIN_WEB_SHOW = 30        # links drawn on the brain page
