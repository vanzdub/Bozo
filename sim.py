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
from robot import beliefs, character, config, faces, fuel, notes, pet, promises, salvage, wants
from robot import brain, inventions, mirror, places as places_, reading, stars, upgrades, workshop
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


def run(days, visitors, scenario, seed=1, ai=False, db=None, grant=False, ending_now=False):
    rng = random.Random(seed)
    st = Store(db or os.path.join(tempfile.mkdtemp(), "sim.db"))
    t0 = time.mktime((2027, 1, 1, 0, 0, 0, 0, 0, -1))
    if ending_now:     # finish at about the real time now, so the page shows today's weather and season
        lt = time.localtime(time.time() - days * 86400)
        t0 = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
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
    told = [0]
    note_tries, note_ok = [0], [0]
    pet_lo = {k: 100 for k in ("charge", "dust", "zoom")}; pet_hi = {k: 0 for k in ("charge", "dust", "zoom")}
    pet_doing = collections.Counter()
    coins_hi = [0]
    parts_hi = {}
    gh_lo, gh_hi, gh_jobs, gh_alarm = {}, {}, collections.Counter(), collections.Counter()
    growth = []      # how far the 2026-12-06 features have come, on a few days: it must be slow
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
            if rng.random() < 0.08:     # some ask him to look something up for them
                plan.append((rng.uniform(8, 23) * 3600, who, "ASK"))
            if rng.random() < 0.2:      # some stick a Wikipedia page on his computer (robot/notes.py)
                plan.append((rng.uniform(8, 23) * 3600, who, "NOTE"))
            if rng.random() < 0.3:      # and some come back and see the page (he tells them his news)
                plan.append((rng.uniform(8, 23) * 3600, who, "LOOK"))
        if scenario == "bots":
            for i in range(200):   # one bot repeating, one bot with varied nonsense
                plan.append((rng.uniform(0, 24) * 3600, "bot-repeat", "Thing1 is a city"))
                plan.append((rng.uniform(0, 24) * 3600, "bot-varied", "Thing%d is a %s" % (rng.randint(0, 5999), rng.choice(KINDS))))
                plan.append((rng.uniform(0, 24) * 3600, "bot-notes", "NOTE"))
        plan.sort()
        pi = 0
        for _ in range(144):                       # 10 minute chunks
            t += 600
            while pi < len(plan) and t0 + d * 86400 + plan[pi][0] <= t:
                _, who, text = plan[pi]
                if text == "LEAVE":
                    lv = faces.level(st, who)
                    objs, places = salvage.allowed(lv)
                    if salvage.leave(st, rng.choice(objs), rng.choice(places), who, "", t, day_key(t), lv)[0]:
                        faces.note(r, who, t)
                elif text == "ASK":
                    promises.make(r, who, "", "Thing%d" % rng.randint(0, 5999), t)
                elif text == "NOTE":
                    note_tries[0] += 1
                    note_ok[0] += notes.leave(r, who, "", "Thing%d" % rng.randint(0, 5999), t)[0]
                elif text == "LOOK":
                    told[0] += len(promises.told(r, who, t))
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
            for k_, v_ in (r.s.get("parts_wear") or {}).items():
                parts_hi[k_] = max(parts_hi.get(k_, 0), round(v_))
            coins_hi[0] = max(coins_hi[0], r.s.get("coins", 0))
            f_ = (r.s.get("garden") or {}).get("plant")
            if f_:      # the greenhouse machines: reading ranges, his jobs, alarms
                for k_ in ("temp", "o2", "co2", "pressure", "battery", "h2", "water", "ice", "nutrients", "dust"):
                    gh_lo[k_] = min(gh_lo.get(k_, 1e9), f_.get(k_, 0)); gh_hi[k_] = max(gh_hi.get(k_, -1e9), f_.get(k_, 0))
                if r.s["action"] == "garden" and f_.get("job"):
                    gh_jobs[f_["job"]["task"]] += 1
                for a_ in f_.get("alarms") or []:
                    gh_alarm[a_] += 1
            p_ = r.s["pet"]
            pet_doing[p_["doing"]] += 1
            for k in pet_lo:
                pet_lo[k] = min(pet_lo[k], p_[k]); pet_hi[k] = max(pet_hi[k], p_[k])
        r.s["last_ts"] = t
        if grant:   # the owner grants every wish that has waited two days
            for w in list(r.s.get("wants") or []):
                if w["status"] == "open" and t - w["at"] > 2 * 86400:
                    wants.grant(r, w["id"], t, "")
        for k, b in (r.s.get("beliefs") or {}).items():
            bel_lo[k] = min(bel_lo.get(k, 1), b["sure"]); bel_hi[k] = max(bel_hi.get(k, 0), b["sure"])
        if d + 1 in (1, 3, 7, 14, 30, 60, 90, 180, 270, 365) or d == days - 1:
            s_ = r.s
            pl_ = places_.st(s_)
            growth.append((d + 1, dict(
                read=reading.state(s_)["level"], words=reading.state(s_)["words"], shelf=len(s_.get("shelf") or []),
                stars=len(stars.st(s_)["stars"]), groups=len(stars.st(s_)["groups"]),
                built=len(workshop.st(s_)["built"]), places=sum(pl_[k]["step"] for k in places_.ORDER),
                clues=len((s_.get("signals") or {}).get("heard", [])), upgrades=len(upgrades.st(s_)["have"]),
                mail=(s_.get("mail") or {}).get("n", 0), beetle=bool((s_.get("beetle") or {}).get("found")),
                fears="%d/%d" % (round((s_.get("fears") or {}).get("storms", 0)), round((s_.get("fears") or {}).get("dark", 0))),
                bad=s_.get("bad_days", 0), inv=inventions.st(s_)["n"], invlv=inventions.st(s_)["level"],
                know="%d/%d" % (inventions.st(s_)["know"]["topics"], inventions.st(s_)["know"]["pages"]),
                self="%d/%d/%d/%d" % (len(mirror.st(s_)["wonders"]), sum(w["stage"] for w in mirror.st(s_)["wonders"]),
                                      len(mirror.st(s_)["noticed"]), len(mirror.st(s_)["changes"])))))
        if (d + 1) % 30 == 0 or d == days - 1:
            monthly.append((d + 1, r.active_count(), st.count_memories(), st.count_memories("forgotten_at IS NOT NULL"),
                            {k: round(v, 2) for k, v in fuel.levels(r.s["stocks"]).items()}))
    r.save()     # so --keep-db shows the simulated Bozo as he ended up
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
    mind["notes"] = dict(tries=note_tries[0], left=note_ok[0],
                         by=collections.Counter(n["status"] for n in s.get("notes") or []),
                         read=sum(st.counter_get("notes_read", k) for k in days_keys))
    mind["reading"] = dict(pages=st.count_readings(), reminded=st.count_readings("reminded IS NOT NULL"),
                           clicked=st.count_readings("came_from != ''"), sessions=s.get("browse_seq", 0),
                           max_day=max(pages or [0]), sketches=s.get("sketches", 0),
                           on_rack=st.count_sketches(), waiting=len(s.get("sketch_next") or []))
    levels = collections.Counter(faces.level(st, row["hash"]) for row in st.q("select distinct hash from visits"))
    mind["extra"] = dict(
        pet=dict(doing=pet_doing, lo=pet_lo, hi=pet_hi, cleaned=s["pet"]["cleaned"], fetched=s["pet"]["fetched"],
                 flat=s["pet"]["flat"], log=(s["pet"]["log"] or [{}])[-1].get("text", "")),
        promises=collections.Counter(p_["status"] for p_ in s.get("promises") or []), told=told[0],
        faces=levels, character=[c["line"] for c in s.get("character") or []],
        character_events=[e["text"] for e in st.q("select text from events where type='character' order by id")],
        letters=st.one("select count(*) n from letters")["n"],
        last_letter=(st.one("select text from letters order by id desc limit 1") or {}).get("text", ""),
        whatson=[e["text"] for e in st.q("select text from events where type='whatson' and text like '%:%'")])
    mind["cafe"] = dict(earned=s.get("coins_earned", 0), visits=s.get("cafe_visits", 0), coins=s.get("coins", 0),
                        coins_hi=coins_hi[0], snacks=len(st.q("select id from events where type='cafe' and text like '%Bolt Bits%'")))
    g = s.get("garden") or {}
    nb = s.get("neighbour") or {}
    dream_rows = st.q("select text from events where type='dream'")
    mind["alive"] = dict(
        weather=collections.Counter(s.get("weather_counts") or {}),
        seasons=s.get("seasons_seen") or [],
        frostbots=s.get("frostbots", 0),
        garden=dict(pots=len(g.get("pots") or []), skill=round(g.get("skill", 0), 1), planted=g.get("planted", 0),
                    picked=g.get("picked", 0), lost=g.get("lost", 0),
                    now=[(p_["kind"], round(p_["growth"])) for p_ in g.get("pots") or [] if p_]),
        greenhouse=dict(lo=gh_lo, hi=gh_hi, jobs=gh_jobs, alarms=gh_alarm, faults=(g.get("plant") or {}).get("faults", 0),
                        fixed=(g.get("plant") or {}).get("fixed", 0), cuts=(g.get("plant") or {}).get("power_cuts", 0),
                        open=[k_ for k_, m_ in ((g.get("plant") or {}).get("machines") or {}).items() if m_["fault"]],
                        wear={k_: round(m_["wear"]) for k_, m_ in ((g.get("plant") or {}).get("machines") or {}).items()}),
        neighbour=dict(met=nb.get("met"), friend=round(nb.get("friend", 0)), came=nb.get("visits_in", 0),
                       went=nb.get("visits_out", 0), argued=nb.get("arguments", 0), made_up=nb.get("made_up", 0),
                       helped=nb.get("helped", 0)),
        parts={k: round(v) for k, v in (s.get("parts_wear") or {}).items()}, parts_hi=parts_hi,
        oilings=s.get("oilings", 0), shop=s.get("shop_visits", 0),
        quirks=[m["line"] for m in (s.get("quirks") or {}).get("mine") or []],
        fav=(s.get("fav") or {}).get("spot"), routine=(s.get("routine") or {}).get("action"),
        quirk_events=[e["text"] for e in st.q("select text from events where type='quirk' order by id")],
        dreams_told=s.get("dreams_told", 0), dreams=st.count_memories("kind='dream'"),
        last_dreams=[e["text"] for e in st.q("select text from events where type='dream' order by id desc limit 3")],
        last_diary=(st.one("select text from diary order by id desc limit 1") or {}).get("text", ""))
    mind["growth"] = growth
    mind["mirror"] = dict(events=[e["text"] for e in st.q("select text from events where type='self' order by id")],
                          pub=mirror.public(s, t))
    mind["brain"] = dict(events=[e["text"] for e in st.q("select text from events where type='thought' order by id")],
                         pub=brain.public(SimBrainView(s, st), t), learn=brain.st(s)["learn"])
    return dict(state=s, mind=mind, body=body, acts=acts, moods=moods, lo=lo, hi=hi, monthly=monthly, look=look, hits=hits, miss=miss,
                fuel_by=fuel_by, lessons=st.count_memories(), rejected=st.q("select name, sum(value) v from counters where name like 'rejected_%' group by name"))


def report(days, visitors, scenario, ai=False, db=None, grant=False, ending_now=False):
    out = run(days, visitors, scenario, ai=ai, db=db, grant=grant, ending_now=ending_now)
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
    nt = mi["notes"]
    lines += ["Notes on his computer: %d tries, %d stuck on his screen, %d read (%.1f/day); last %d kept: %s"
              % (nt["tries"], nt["left"], nt["read"], nt["read"] / days, sum(nt["by"].values()), dict(nt["by"]))]
    lines += ["Research rack: %d drawings of his own reading (%.2f/day), %d kept in his folder, %d pages waiting to be drawn"
              % (rd["sketches"], rd["sketches"] / days, rd["on_rack"], rd["waiting"])]
    c = mi["cafe"]
    lines += ["Tim Bolts: %d coins earned (%.1f/day), %d coffee runs (%.2f/day), %d with Bolt Bits, %d coins on his card now (max %d)" % (
        c["earned"], c["earned"] / days, c["visits"], c["visits"] / days, c["snacks"], c["coins"], c["coins_hi"])]
    if ai:
        a = mi["ai"]
        lines += ["AI choices (fake careless model): %d calls (%.1f/day), %d plans, %d bad replies, %d moves used, %d refused by the world" % (
            a["calls"], a["calls"] / days, a["plans"], a["failed"], a["picks"], a["refused"])]
    x = mi["extra"]
    pt = sum(x["pet"]["doing"].values())
    lines += ["", "Pip: " + ", ".join("%s %.0f %%" % (k, 100 * n / pt) for k, n in x["pet"]["doing"].most_common())
              + "; charge %d-%d, dust %d-%d, zoom %d-%d; cleaned %d, fetched %d, ran flat %d" % (
                  x["pet"]["lo"]["charge"], x["pet"]["hi"]["charge"], x["pet"]["lo"]["dust"], x["pet"]["hi"]["dust"],
                  x["pet"]["lo"]["zoom"], x["pet"]["hi"]["zoom"], x["pet"]["cleaned"], x["pet"]["fetched"], x["pet"]["flat"]),
              "Pip's last log: " + x["pet"]["log"],
              "Promises: %s, told on a later visit: %d" % (dict(x["promises"]), x["told"]),
              "Visitors by familiarity: %s" % dict(x["faces"]),
              "What's on: %d events (%s)" % (len(x["whatson"]), ", ".join(sorted(collections.Counter(
                  w.split(":")[0] for w in x["whatson"]))) or "none"),
              "Character sheet now: %s" % ("; ".join(x["character"]) or "empty"),
              "Character changes: %d (%d new, %d crossed out)" % (len(x["character_events"]),
                  sum(1 for e in x["character_events"] if "new" in e), sum(1 for e in x["character_events"] if "crossed" in e)),
              "Weekly letters: %d. Last one:" % x["letters"], "  " + x["last_letter"]]
    al = mi["alive"]
    lines += ["", "Weather: " + ", ".join("%s %d" % kv for kv in al["weather"].most_common()) + "; %d frostbots" % al["frostbots"],
              "Seasons that came: " + (", ".join(al["seasons"]) or "no change"),
              "Garden: %(pots)d pots, skill %(skill)s, planted %(planted)d, picked %(picked)d, lost %(lost)d, growing %(now)s" % al["garden"],
              "Greenhouse machines: %d faults, %d fixed, %d power cuts, open now %s; wear now %s" % (
                  al["greenhouse"]["faults"], al["greenhouse"]["fixed"], al["greenhouse"]["cuts"], al["greenhouse"]["open"] or "none",
                  al["greenhouse"]["wear"]),
              "  readings: " + ", ".join("%s %.0f-%.0f" % (k_, al["greenhouse"]["lo"][k_], al["greenhouse"]["hi"][k_]) for k_ in al["greenhouse"]["lo"]),
              "  his shift jobs (10-min steps): " + (", ".join("%s %d" % kv for kv in al["greenhouse"]["jobs"].most_common()) or "none"),
              "  alarms (10-min steps): " + (", ".join("%s %d" % kv for kv in al["greenhouse"]["alarms"].most_common()) or "none"),
              "Neighbour: met %(met)s, friendship %(friend)d, she came %(came)d times, he went %(went)d times, "
              "%(argued)d arguments, made up %(made_up)d, she fixed something %(helped)d times" % al["neighbour"],
              "Parts now %s, highest %s; %d oilings, %d services at the Fix-It Booth" % (al["parts"], al["parts_hi"], al["oilings"], al["shop"]),
              "Little habits: %s; favourite spot: %s; morning routine: %s" % ("; ".join(al["quirks"]) or "none", al["fav"], al["routine"]),
              "  " + " | ".join(al["quirk_events"][-6:]),
              "Dreams: %d dreamed, %d told in the morning. Last: %s" % (al["dreams"], al["dreams_told"], " | ".join(al["last_dreams"])),
              "Last diary: " + al["last_diary"]]
    lines += ["", "Slow growth (2026-12-06 features; reading level 0-10, places = steps figured out of 20, fears = storms/dark):",
              "  day  read words shelf stars groups built places clues upgrades mail beetle fears  bad days  invented kind  knows/pages"
              "  himself (questions/answers grown/noticed/changes)"]
    lines += ["  %-4d %4d %5d %5d %5d %6d %5d %6d %5d %8d %4d %6s %6s %4d" % (
        d_, g_["read"], g_["words"], g_["shelf"], g_["stars"], g_["groups"], g_["built"], g_["places"], g_["clues"],
        g_["upgrades"], g_["mail"], "yes" if g_["beetle"] else "no", g_["fears"], g_["bad"]) +
        "  %8d %-10s %-11s %s" % (g_["inv"], inventions.KINDS[g_["invlv"]][0], g_["know"], g_["self"]) for d_, g_ in mi["growth"]]
    mr = mi["mirror"]
    lines += ["", "Knowing himself: %d new thoughts about himself (%.2f/day), %d notes to himself kept" % (
        len(mr["events"]), len(mr["events"]) / days, len(mirror.st(out["state"])["notes"]))]
    lines += ["  " + e for e in mr["events"][:8]] + (["  ..."] if len(mr["events"]) > 12 else []) + ["  " + e for e in mr["events"][8:][-4:]]
    lines += ["  noticed now: " + (" | ".join(n["line"] for n in mr["pub"]["noticed"]) or "nothing")]
    lines += ["  wonders now: " + (" | ".join("%s (%d/%d)" % (w["q"], w["stage"] + 1, w["stages"]) for w in mr["pub"]["wonders"]) or "none")]
    br = mi["brain"]
    pb = br["pub"]
    ins = [e for e in br["events"] if e.startswith(("I've noticed", "I used to"))]
    kept = [i["line"] for i in pb["insights"]]
    lines += ["", "Brain engine: %d memory links (strongest %.2f), %d trains of thought logged, %d things learned said out loud" % (
        pb["links"], max([e["w"] for e in pb["web"]["edges"]] or [0]), len(br["events"]) - len(ins), len(ins))]
    lines += ["  " + e for e in ins[:8]] + ["  he knows now: " + (" | ".join(kept) or "nothing yet")]
    lines += ["  on his mind: " + (" | ".join("%s (%.1f)" % (m["what"], m["w"]) for m in pb["mind"]) or "nothing")]
    lines += ["  thoughts: " + " | ".join([e for e in br["events"] if e not in ins][-4:])]
    rows = sorted(((k, v) for k, v in br["learn"].items() if v[1] >= 12), key=lambda kv: -kv[1][0])
    lines += ["  learned (points/hour better, tries): " + ", ".join("%s %.1f/%d" % (k, v[0], v[1]) for k, v in rows[:6])]
    lines += ["Rejected: " + (", ".join("%s %d" % (r["name"][9:], r["v"]) for r in out["rejected"]) or "none")]
    return "\n".join(lines)


class SimBrainView:
    """Just what brain.public needs from a robot."""
    def __init__(self, s, store):
        self.s, self.store = s, store


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--visitors", type=int, default=15)
    ap.add_argument("--scenario", default="normal", choices=["normal", "bots"])
    ap.add_argument("--ai", action="store_true", help="let a careless fake model choose actions from the menu")
    ap.add_argument("--grant", action="store_true", help="the owner grants every wish that has waited two days")
    ap.add_argument("--keep-db", default=None, help="save the simulated Bozo to this file (to look at with devserver.py)")
    ap.add_argument("--ending-now", action="store_true", help="simulate the days up to today (handy with --keep-db)")
    a = ap.parse_args()
    print(report(a.days, a.visitors, a.scenario, a.ai, a.keep_db, a.grant, a.ending_now))
