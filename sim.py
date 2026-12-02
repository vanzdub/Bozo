#!/usr/bin/env python3
"""Long-run simulation on a fake clock with fake research (no network).

    python3 sim.py --days 365 --visitors 20
    python3 sim.py --days 30 --scenario bots     # compare bots with real teachers

Reports the action mix, moods, need ranges, memory and rack growth, hidden
progress levels, lookups per day and cache hit rate.
"""
import argparse, collections, os, random, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from robot import config, fuel
from robot.engine import Robot, day_key
from robot.lessons import Teacher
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


def run(days, visitors, scenario, seed=1):
    rng = random.Random(seed)
    st = Store(os.path.join(tempfile.mkdtemp(), "sim.db"))
    t0 = time.mktime((2027, 1, 1, 0, 0, 0, 0, 0, -1))
    r = Robot(st, rng=random.Random(seed), now=t0)
    res = FakeResearcher(synthetic(6000))
    teacher = Teacher(r, res)
    acts, moods = collections.Counter(), collections.Counter()
    lo = {k: 100 for k in config.NEEDS}; hi = {k: 0 for k in config.NEEDS}
    monthly = []
    wears = []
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
                teacher.teach(text, "", who, t)
                pi += 1
            teacher.process_queue(t, 20)
            r._step(t, 10)
            acts[r.s["action"]] += 1
            moods[r.mood(t)] += 1
            for k in config.NEEDS + ("wear",):
                lo[k] = min(lo.get(k, 100), r.s[k]); hi[k] = max(hi.get(k, 0), r.s[k])
            wears.append(r.s["wear"])
        r.s["last_ts"] = t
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
    return dict(body=body, acts=acts, moods=moods, lo=lo, hi=hi, monthly=monthly, look=look, hits=hits, miss=miss,
                fuel_by=fuel_by, lessons=st.count_memories(), rejected=st.q("select name, sum(value) v from counters where name like 'rejected_%' group by name"))


def report(days, visitors, scenario):
    out = run(days, visitors, scenario)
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
    lines += ["Rejected: " + (", ".join("%s %d" % (r["name"][9:], r["v"]) for r in out["rejected"]) or "none")]
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--visitors", type=int, default=15)
    ap.add_argument("--scenario", default="normal", choices=["normal", "bots"])
    a = ap.parse_args()
    print(report(a.days, a.visitors, a.scenario))
