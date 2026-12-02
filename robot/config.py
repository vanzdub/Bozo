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
}

# questions he asks visitors (robot/questions.py)
QUESTION_HOURS = 10        # after this long unanswered he may wonder about something else
QUESTION_PAUSE_MIN = 30   # after an answer he thinks about it this long before asking again
ANSWER_FX = {"curiosity": -12, "loneliness": -6}   # how good an answer feels (no extra fuel)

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
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
LLM_DAILY_CAP = int(os.environ.get("BOZO_LLM_DAILY_CAP", 200))
LLM_SPEECH_SHARE = 0.25    # at most this share of the cap goes to speech
LLM_THOUGHT_EVERY_MIN = 45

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
