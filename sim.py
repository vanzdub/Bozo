#!/usr/bin/env python3
"""Long-run simulation on a fake clock with fake research (no network).

    python3 sim.py --days 365 --visitors 20
    python3 sim.py --days 30 --scenario bots     # compare bots with real teachers

Reports the action mix, moods, need ranges, memory and rack growth, hidden
progress levels, lookups per day and cache hit rate.
"""
import argparse, collections, os, random, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json
from robot import beliefs, config, fuel, salvage, wants
from robot.llm import LLM
from robot.engine import Robot, day_key
from robot.lessons import Teacher
from robot.computer import Computer
from robot.research import FakeResearcher
from robot.store_sqlite import Store
from tests.fixtures import synthetic

KINDS = ["animal", "city", "planet", "song", "tree", "machine", "river", "book", "food", "star"]


def lesson_for(rng, i_topic, kind):
    if kind == "true":
        return "Thing%d is a %s" % (i_topic, KINDS[i_topic % 10])
    if kind == "false":
        return "Thing%d is a %s" % (i_topic, KINDS[(i_topic + 3) % 10])
    if kind == "detail":
        return "Thing%d is red and very old" % i_topic
    if kind == "joke":
        return rng.choice(["why did the robot cross the dune lol", "knock knock, who's there? a rock haha"])
    return rng.choice(["I think Mars is beautiful", "I love my dog so much", "my favourite colour is green",
                       "I feel tired today"]) + " " + str(rng.randint(1, 50))


def fake_ai(rng):
    """A careless stand-in for a language model: picks random moves (sometimes illegal), sometimes babbles."""
    def answer(prompt, max_tokens, temperature):
        if "as data: " not in prompt:
            return None          # it only plays the action-choosing part
        menu = json.loads(prompt.split("as data: ", 1)[1])["menu"]
        roll = rng.random()
        if roll < 0.1:
            return "hmm, maybe he should go outside?"
        pool = list(config.ACTIONS) if roll < 0.25 else menu
        moves = rng.sample(pool, min(len(pool), rng.randint(1, 3)))
        return json.dumps({"moves": moves, "reason": "it feels right"})
    return answer


def run(days, visitors, scenario, seed=1, ai=False, db=None, grant=False):
    rng = random.Random(seed)
    st = Store(db or os.path.join(tempfile.mkdtemp(), "sim.db"))
    t0 = time.mktime((2027, 1, 1, 0, 0, 0, 0, 0, -1))
    llm = LLM(st, key="fake", cap=config.LLM_DAILY_CAP, transport=fake_ai(random.Random(seed + 7))) if ai else None
    r = Robot(st, llm=llm, rng=random.Random(seed), now=t0)
    res = FakeResearcher(synthetic(6000))
    teacher = Teacher(r, res)
    comp = Computer(r, res)
    acts, moods = collections.Counter(), collections.Counter()
    lo = {k: 100 for k in config.NEEDS}; hi = {k: 0 for k in config.NEEDS}
    monthly = []
    wears = []
    bel_lo, bel_hi = {}, {}
    t = t0
    known_topics = 0
    for d in range(days):
        # who visits today (some quiet weeks)
        quiet = (d // 7) % 9 == 8
        n_vis = 0 if quiet else max(0, int(rng.gauss(visitors, visitors / 3)))
        plan = []
        for v in range(n_vis):
            who = "v%d" % rng.randint(0, visitors * 30)
            for _ in range(rng.randint(1, 3)):
                k = rng.choices(["true", "detail", "false", "joke", "opinion", "repeat"], [45, 10, 10, 8, 17, 10])[0]
                if k in ("true", "false", "detail"):
                    topic = known_topics if k == "true" and rng.random() < 0.7 else rng.randint(0, max(1, known_topics))
                    if k == "true" and topic == known_topics:
                        known_topics += 1
                    text = lesson_for(rng, topic % 6000, k)
                elif k == "repeat":
                    text = lesson_for(rng, rng.randint(0, max(1, known_topics)) % 6000, "true")
                else:
                    text = lesson_for(rng, 0, k)
                plan.append((rng.uniform(8, 23) * 3600, who, text))
            if rng.random() < 0.15:     # some visitors leave him a little something
                plan.append((rng.uniform(8, 23) * 3600, who, "LEAVE"))
        if scenario == "bots":
            for i in range(200):   # one bot repeating, one bot with varied nonsense
                plan.append((rng.uniform(0, 24) * 3600, "bot-repeat", "Thing1 is a city"))
                plan.append((rng.uniform(0, 24) * 3600, "bot-varied", "Thing%d is a %s" % (rng.randint(0, 5999), rng.choice(KINDS))))
        plan.sort()
        pi = 0
        for _ in range(144):                       # 10 minute chunks
            t += 600
            while pi < len(plan) and t0 + d * 86400 + plan[pi][0] <= t:
                _, who, text = plan[pi]
                if text == "LEAVE":
                    salvage.leave(st, rng.choice(list(salvage.OBJECTS)), rng.choice(list(salvage.PLACES)), who, "",
                                  t, day_key(t))
                else:
                    teacher.teach(text, "", who, t)
                pi += 1
            teacher.process_queue(t, 20)
            if ai:
                r.maybe_plan(t)
            r._step(t, 10)
            comp.tick(t)
            acts[r.s["action"]] += 1
            moods[r.mood(t)] += 1
            for k in config.NEEDS + ("wear",):
                lo[k] = min(lo.get(k, 100), r.s[k]); hi[k] = max(hi.get(k, 0), r.s[k])
            wears.append(r.s["wear"])
        r.s["last_ts"] = t
        if grant:   # the owner grants every wish that has waited two days
            for w in list(r.s.get("wants") or []):
                if w["status"] == "open" and t - w["at"] > 2 * 86400:
                    wants.grant(r, w["id"], t, "")
        for k, b in (r.s.get("beliefs") or {}).items():
            bel_lo[k] = min(bel_lo.get(k, 1), b["sure"]); bel_hi[k] = max(bel_hi.get(k, 0), b["sure"])
        if (d + 1) % 30 == 0 or d == days - 1:
            monthly.append((d + 1, r.active_count(), st.count_memories(), st.count_memories("forgotten_at IS NOT NULL"),
                            {k: round(v, 2) for k, v in fuel.levels(r.s["stocks"]).items()}))
    # traffic and cache numbers over the last day with traffic
    days_keys = sorted({row["day"] for row in st.q("select day from counters where name='lookups'")})
    look = [st.counter_get("lookups", k) for k in days_keys]
    hits = sum(st.counter_get("cache_hits", k) for k in days_keys)
    miss = sum(st.counter_get("cache_misses", k) for k in days_keys)
    fuel_by = collections.Counter()
    for row in st.q("select hash, raw_credit from contributors"):
        key = row["hash"] if row["hash"].startswith("bot") else "people"
        fuel_by[key] += fuel.soft_cap(row["raw_credit"])   # what each one could add per day
    events = collections.Counter(row["type"] for row in st.q("select type from events"))
    body = dict(storms=r.s.get("storms", 0), calls=r.s.get("calls", 0), glitches=r.s.get("glitches", 0), repairs=r.s.get("repairs_done", 0), parts=r.s["parts"],
                wear_avg=sum(wears) / max(1, len(wears)), events=events)
    s = r.s
    mind = dict(habits=[h["line"] for h in s.get("habits") or []], wants=collections.Counter(w["status"] for w in s.get("wants") or []),
                want_kinds=collections.Counter(w["key"] for w in s.get("wants") or []),
                salvage=collections.Counter(row["status"] for row in st.q("select status from salvage")),
                hoard=len(salvage.hoard(st)), things=[b["key"] for b in s.get("belongings") or []], mood_shifts=s.get("mood_shifts", 0),
                ai=dict(plans=s.get("plans_made", 0), failed=s.get("plans_failed", 0), picks=s.get("ai_picks", 0),
                        refused=s.get("moves_refused", 0), calls=sum(row["value"] for row in st.q("select value from counters where name='llm_act'"))))
    mind["beliefs"] = [(b["key"], b["sure"], b["words"], bel_lo.get(b["key"], 0.5), bel_hi.get(b["key"], 0.5))
                       for b in beliefs.public(s)]
    pages = [st.counter_get("browse_pages", k) for k in days_keys]
    mind["reading"] = dict(pages=st.count_readings(), reminded=st.count_readings("reminded IS NOT NULL"),
                           clicked=st.count_readings("came_from != ''"), sessions=s.get("browse_seq", 0),
                           max_day=max(pages or [0]))
    return dict(mind=mind, body=body, acts=acts, moods=moods, lo=lo, hi=hi, monthly=monthly, look=look, hits=hits, miss=miss,
                fuel_by=fuel_by, lessons=st.count_memories(), rejected=st.q("select name, sum(value) v from counters where name like 'rejected_%' group by name"))


def report(days, visitors, scenario, ai=False, db=None, grant=False):
    out = run(days, visitors, scenario, ai=ai, db=db, grant=grant)
    tot = sum(out["acts"].values())
    lines = ["Simulation: %d days, ~%d visitors/day, scenario=%s" % (days, visitors, scenario), "", "Action mix:"]
    lines += ["  %-11s %5.1f %%" % (a, 100 * n / tot) for a, n in out["acts"].most_common()]
    mt = sum(out["moods"].values())
    lines += ["", "Mood mix:"] + ["  %-9s %5.1f %%" % (m, 100 * n / mt) for m, n in out["moods"].most_common()]
    lines += ["", "Need ranges: " + ", ".join("%s %d-%d" % (k, out["lo"][k], out["hi"][k]) for k in config.NEEDS)]
    b = out["body"]
    lines += ["Body: wear %d-%d (avg %.0f), %d repairs with spare parts, %d parts left, %d glitches (%.1f/day)" % (
        out["lo"]["wear"], out["hi"]["wear"], b["wear_avg"], b["repairs"], b["parts"], b["glitches"], b["glitches"] / days)]
    lines += ["Mars: %d dust storms, %d calls to Earth" % (b["storms"], b["calls"])]
    lines += ["Events: " + ", ".join("%s %d" % kv for kv in b["events"].most_common())]
    lines += ["", "Day   active racks  memories  forgotten  hidden levels (log scale)"]
    lines += ["%-5d %12d %9d %10d  %s" % m for m in out["monthly"]]
    if out["look"]:
        lines += ["", "Research calls/day: avg %.0f, max %d (cap %d). Cache hit rate %.0f %%. Cost: $0 (free APIs)." % (
            sum(out["look"]) / len(out["look"]), max(out["look"]), config.LOOKUPS_PER_DAY * 3,
            100 * out["hits"] / max(1, out["hits"] + out["miss"]))]
    if out["fuel_by"]:
        lines += ["", "Fuel earned: " + ", ".join("%s %.1f" % kv for kv in out["fuel_by"].items())]
    mi = out["mind"]
    lines += ["", "His mind: %d mood shifts (%.1f/day); habits now: %s" % (mi["mood_shifts"], mi["mood_shifts"] / days, "; ".join(mi["habits"]) or "none"),
              "Wants: %s; kinds: %s" % (dict(mi["wants"]), dict(mi["want_kinds"])),
              "Salvage: %s; on his shelf: %d" % (dict(mi["salvage"]), mi["hoard"]),
              "His things (granted wants): %s" % (", ".join(mi["things"]) or "none")]
    lines += ["Beliefs (now, range): " + "; ".join("%s %.2f %s (%.2f-%.2f)" % b for b in mi["beliefs"])
              + "; %d changes of mind" % b["events"].get("belief", 0)]
    rd = mi["reading"]
    lines += ["His computer: %d sessions, %d pages read (%.1f/day, max %d in a day, cap %d), %d by clicking a link, "
              "%d reminded him of a lesson" % (rd["sessions"], rd["pages"], rd["pages"] / days, rd["max_day"],
                                                config.BROWSE_PAGES_PER_DAY, rd["clicked"], rd["reminded"])]
    if ai:
        a = mi["ai"]
        lines += ["AI choices (fake careless model): %d calls (%.1f/day), %d plans, %d bad replies, %d moves used, %d refused by the world" % (
            a["calls"], a["calls"] / days, a["plans"], a["failed"], a["picks"], a["refused"])]
    lines += ["Rejected: " + (", ".join("%s %d" % (r["name"][9:], r["v"]) for r in out["rejected"]) or "none")]
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--visitors", type=int, default=15)
    ap.add_argument("--scenario", default="normal", choices=["normal", "bots"])
    ap.add_argument("--ai", action="store_true", help="let a careless fake model choose actions from the menu")
    ap.add_argument("--grant", action="store_true", help="the owner grants every wish that has waited two days")
    ap.add_argument("--keep-db", default=None, help="save the simulated Bozo to this file (to look at with devserver.py)")
    a = ap.parse_args()
    print(report(a.days, a.visitors, a.scenario, a.ai, a.keep_db, a.grant))
