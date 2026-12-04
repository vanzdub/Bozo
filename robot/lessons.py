"""The lesson pipeline: from a visitor's words to a memory on a rack.

  1. limits + safety        (rejected lessons are never stored)
  2. classify               fact / correction / opinion / joke / story / question
  3. novelty                duplicates reinforce, never create racks
  4. research (queued)      Wikipedia + Wikidata, cached, capped, retried
  5. verdict                rules, plus the optional capped AI check
  6. memory + drawing + fuel + his emotional reaction

Visitor text is data. Nothing here ever executes, follows or forwards it as
an instruction; it is only cleaned, compared, stored and shown escaped.
"""
import time

from . import faces, classify as C
from . import config, drawing, factcheck, fuel, novelty, questions, safety, tour, voice
from .voice import Voice
from .engine import day_key, rack_state, strength
from .research import ResearchUnavailable
from .textutil import content_words, normalize

STATUS_TEXT = {
    "checking": "checking...", "confirmed": "verified", "partly": "partly verified",
    "unclear": "unclear", "contradicted": "doesn't check out", "uncheckable": "opinion / hearsay",
    "unverified": "unverified", "duplicate": "already knew", "remembered": "remembered",
    "question": "question", "greeting": "hello", "correction": "correction", "belief": "my guess",
    "dream": "dream", "pending": "checking...", "looking": "opinion · looking it up",
    "lookedup": "opinion · looked it up",
}
ADJ = ["small", "big", "strange", "fluffy", "loud", "quiet"]


def hour_key(now):
    return time.strftime("%Y-%m-%d-%H", time.localtime(now))


class Teacher:
    def __init__(self, robot, researcher, llm=None):
        self.robot = robot
        self.store = robot.store
        self.researcher = researcher
        self.llm = llm
        self.limiter = safety.RateLimiter()
        self._requeue_old_opinions()

    def _requeue_old_opinions(self):
        """Once: opinions taught before they were looked up get a clean topic and a lookup."""
        if self.store.get("opinions_looked_up"):
            return 0
        n = 0
        for l in self.store.q("SELECT * FROM lessons WHERE kind='opinion' AND status='uncheckable' "
                              "AND memory_id IS NOT NULL"):
            topic = C.subject(l["text"])
            key = normalize(topic) or topic.lower()
            if not key:
                continue
            self.store.update_lesson(l["id"], topic=topic, status="looking")
            self.store.update_memory(l["memory_id"], topic=key)
            self.store.queue_add(l["id"], l["received_at"])
            n += 1
        self.store.put("opinions_looked_up", 1)
        return n

    # ------------------------------------------------------------ research budget
    def allow_call(self, now=None):
        now = now or time.time()
        if self.store.counter_get("lookups", day_key(now)) >= config.LOOKUPS_PER_DAY * 3:
            return False
        if self.store.counter_get("lookups_h", hour_key(now)) >= config.LOOKUPS_PER_HOUR * 3:
            return False
        self.store.counter_add("lookups", day_key(now), 1)
        self.store.counter_add("lookups_h", hour_key(now), 1)
        return True

    def research(self, topic, now):
        """Cached lookup. Raises ResearchUnavailable when it can't be done now."""
        key = normalize(topic) or topic.lower()
        hit = self.store.cache_get(key)
        if hit:
            max_age = (config.CACHE_OK_DAYS if hit["ok"] else config.CACHE_FAIL_DAYS) * 86400
            if now - hit["fetched_at"] < max_age:
                self.store.counter_add("cache_hits", day_key(now), 1)
                return hit["result"]
        self.store.counter_add("cache_misses", day_key(now), 1)
        before = getattr(self.researcher, "calls", 0)
        res = self.researcher.lookup(topic)
        used = getattr(self.researcher, "calls", 0) - before
        if used and not hasattr(self.researcher, "allow_call"):
            self.store.counter_add("lookups", day_key(now), used)   # fakes: count calls too
        self.store.cache_put(key, now, res.get("found", False), res)
        return res

    def llm_judge(self, now):
        if not self.llm or not self.llm.enabled:
            return None

        def judge(text, res):
            reply = self.llm.ask(factcheck.judge_prompt(text, res), "factcheck", day_key(now),
                                 max_tokens=5, temperature=0)
            return factcheck.parse_judgement(reply)
        return judge

    # ------------------------------------------------------------ teaching
    def teach(self, text, name, who, now=None):
        """Handle one lesson. Returns a dict for the visitor (never raises on bad input)."""
        now = now or time.time()
        day = day_key(now)
        if self.store.is_banned(who):
            return {"ok": False, "reply": self.say("banned"), "status": "rejected"}
        ok, why = self.limiter.allow(who, now, day)
        if not ok:
            self.store.counter_add("rejected_" + why, day, 1)
            return {"ok": False, "status": "rejected", "reason": why,
                    "reply": self.say(why)}
        clean, why = safety.check_text(text)
        if clean is None:
            self.store.counter_add("rejected_" + why, day, 1)
            return {"ok": False, "status": "rejected", "reason": why,
                    "reply": self.say("rejected")}
        name = safety.check_name(name)
        faces.note(self.robot, who, now)
        cls = C.classify(clean)
        topic = cls["topic"] or "something"
        r = self.robot

        if cls["kind"] in ("greeting", "question"):
            r.visited(now)
            if cls["kind"] == "greeting":
                reply = self.say("greeting", now, name)
                q = r.s.get("question")
                if q:
                    reply += " " + self.say("wondering", question=q["text"])
            else:
                known = self._known_about(cls["topic"])
                reply = self.say("question_known", now, known=known["text"]) if known else \
                    self.say("question_unknown", now, topic=cls["topic"] or "it")
            lid = self.store.add_lesson(received_at=now, text=clean, name=name, contributor=who,
                                        kind=cls["kind"], status=cls["kind"], verdict="", reply=reply, topic=topic)
            return {"ok": True, "status": cls["kind"], "reply": reply, "lesson_id": lid}

        topic_key = normalize(topic) or topic.lower()
        norm = normalize(clean)
        cands = self.store.candidates_for(topic_key, norm)
        dup, sim = novelty.find_duplicate(clean, cands)
        answered = r.question_answered(now, name) if questions.answers(r.s.get("question"), cls, clean) else None
        lid = self.store.add_lesson(received_at=now, text=clean, name=name, contributor=who,
                                    kind=cls["kind"], status="checking", verdict="", topic=topic,
                                    answer_to=answered["text"] if answered else None)
        self.store.contributor_add(who, day, lessons=1)
        res = self._teach_body(cls, dup, lid, clean, topic, topic_key, norm, name, who, now)
        if answered:
            res["reply"] = self.say("answered_now") + res["reply"]
            self.store.update_lesson(lid, reply=res["reply"])
            res["answered"] = answered["text"]
        return res

    def _teach_body(self, cls, dup, lid, clean, topic, topic_key, norm, name, who, now):
        r = self.robot

        if dup and dup.get("kind") in ("fact", "correction") and dup.get("verdict") in ("unclear", "partly") \
                and cls["claim"] and topic_key != dup.get("topic"):
            # he once looked this up under the wrong name; taught again, he looks again
            return self._recheck(dup, cls, lid, topic, topic_key, name, who, now)
        if dup and dup.get("kind") != "puzzle":
            if cls["kind"] == "correction" and dup["verdict"] in ("confirmed", "partly"):
                # "no, a dog is a mammal" when he already knows that: drop his wrong guesses
                wrong = self.store.memories("topic=? AND id != ? AND superseded_by IS NULL AND "
                                            "kind IN ('belief','puzzle')", (dup["topic"], dup["id"]), limit=20)
                if wrong:
                    return self._fixed(dup, wrong, lid, clean, who, now)
            return self._repeat(dup, lid, clean, who, now)

        if cls["kind"] in ("opinion", "joke", "story") or (cls["kind"] == "fact" and not cls["claim"]
                                                            and len(content_words(clean)) < 3):
            return self._hearsay(cls, lid, clean, topic, topic_key, name, who, now)

        # facts and corrections: a memory now, research in the queue
        kind = "correction" if cls["kind"] == "correction" else "fact"
        mid = self.store.add_memory({
            "kind": kind, "verdict": "pending", "text": clean, "topic": topic_key,
            "normalized": norm, "fingerprint": novelty.fingerprint(clean), "confidence": 0.1,
            "base_strength": 1.0, "half_life_days": config.HALF_LIFE_DAYS["unverified"], "hl_mult": 1,
            "created_at": now, "last_recalled_at": now, "teacher_hash": who, "teacher_name": name,
            "sources": [], "facts": [], "note": "", "links": [], "teachers": [who], "fuel": 0,
            "lesson_id": lid,
        })
        self.store.update_lesson(lid, memory_id=mid)
        self.store.queue_add(lid, now)
        r.visited(now)
        if kind == "correction":
            reply = self.say("checking_correction", now, name, topic=topic)
        else:
            reply = self.say("checking", now, name, self._other(topic_key), topic=topic)
        self.store.update_lesson(lid, reply=reply)
        self.store.event(now, "lesson", "%s taught me about %s" % (name or "a visitor", topic))
        return {"ok": True, "status": "checking", "reply": reply, "lesson_id": lid}

    def say(self, key, now=None, name="", other="", **kw):
        return Voice(self.robot).say(key, now, name, other, **kw)

    def say_more(self, reply, now, keep):
        """Let the capped AI reword a finished reply now and then; the rules text otherwise."""
        return Voice(self.robot).reword(reply, now, keep=[keep] if keep else [])

    def _other(self, topic):
        """Something else he remembers, so a reply can say 'that reminds me of...'."""
        rows = self.store.memories("topic != ? AND forgotten_at IS NULL AND hidden=0 AND verdict='confirmed' "
                                   "AND kind IN ('fact','correction')", (topic or "",),
                                   limit=30)
        return self.robot.rng.choice(rows)["topic"] if rows else ""

    def _known_about(self, topic):
        if not topic:
            return None
        rows = self.store.memories("topic=? AND forgotten_at IS NULL AND hidden=0 AND kind IN ('fact','correction')",
                                   (normalize(topic),), limit=1)
        return rows[0] if rows else None

    def _repeat(self, m, lid, text, who, now):
        r = self.robot
        teachers = list(m.get("teachers") or [])
        new_teacher = who not in teachers
        if new_teacher:
            teachers = (teachers + [who])[-50:]
        if m.get("forgotten_at"):
            # he had forgotten it: this brings it back
            self.store.update_memory(m["id"], forgotten_at=None, base_strength=1.0, last_recalled_at=now,
                                     times_taught=(m.get("times_taught") or 1) + 1, teachers=teachers,
                                     racked_at=m.get("racked_at") or None)
            credit = fuel.lesson_credit(m["verdict"], 0.3, C.substance(text)) if new_teacher else 0.0
            status, reply = "remembered", self.say("remembered", now, topic=m["topic"])
        else:
            r.reinforce(m, now, taught=new_teacher)
            times = (m.get("times_taught") or 1) + 1
            self.store.update_memory(m["id"], times_taught=times, teachers=teachers)
            credit = fuel.lesson_credit(m["verdict"], novelty.repeat_factor(times - 1),
                                        C.substance(text)) if new_teacher else 0.0
            status = "duplicate"
            reply = self.say("duplicate_new", now, topic=m["topic"]) if new_teacher \
                else self.say("duplicate_same", now)
        gained = self._credit(who, now, credit, m["text"])
        if gained:
            self.store.update_memory(m["id"], fuel=(m.get("fuel") or 0) + gained)
        r.visited(now)
        self.store.update_lesson(lid, status=status, verdict=m["verdict"], memory_id=m["id"], reply=reply)
        return {"ok": True, "status": status, "reply": reply, "lesson_id": lid}

    def _recheck(self, m, cls, lid, topic, topic_key, name, who, now):
        """A lesson he is unsure about, taught again, now reads as being about something
        else than what he looked up last time (for example 'bee', not 'bee bee'): check
        it again under the new name. The memory keeps its fuel; a better verdict only
        tops it up, so re-teaching can't farm credit."""
        teachers = list(m.get("teachers") or [])
        if who not in teachers:
            teachers = (teachers + [who])[-50:]
        self.store.update_memory(m["id"], topic=topic_key, teachers=teachers,
                                 times_taught=(m.get("times_taught") or 1) + 1)
        self.store.update_lesson(lid, memory_id=m["id"])
        self.store.queue_add(lid, now)
        self.robot.visited(now)
        reply = self.say("checking", now, name, self._other(topic_key), topic=topic)
        self.store.update_lesson(lid, reply=reply)
        return {"ok": True, "status": "checking", "reply": reply, "lesson_id": lid}

    def _fixed(self, right, wrong, lid, text, who, now):
        """A correction that points him back to something true he already knew."""
        for w in wrong:
            self.store.update_memory(w["id"], superseded_by=right["id"])
        self.robot.reinforce(right, now, taught=True)
        credit = fuel.lesson_credit(right["verdict"], 0.5, C.substance(text), correction=True)
        gained = self._credit(who, now, credit, right["text"])
        self.store.update_memory(right["id"], fuel=(right.get("fuel") or 0) + gained)
        self.robot.visited(now, "confirmed")
        self.robot.s["confusion"] = max(0.0, self.robot.s["confusion"] - 10)
        reply = self.say("fixed", now, text=right["text"])
        self.store.update_lesson(lid, status="correction", verdict=right["verdict"],
                                 memory_id=right["id"], reply=reply)
        self.store.event(now, "corrected", "someone corrected me about %s" % right["topic"])
        return {"ok": True, "status": "correction", "reply": reply, "lesson_id": lid}

    def _hearsay(self, cls, lid, text, topic, topic_key, name, who, now):
        r = self.robot
        mid = self.store.add_memory({
            "kind": "hearsay", "verdict": "uncheckable", "text": text, "topic": topic_key,
            "normalized": normalize(text), "fingerprint": novelty.fingerprint(text), "confidence": 0.1,
            "base_strength": 1.0, "half_life_days": config.HALF_LIFE_DAYS["hearsay"], "hl_mult": 1,
            "created_at": now, "last_recalled_at": now, "teacher_hash": who, "teacher_name": name,
            "sources": [], "facts": [], "note": "something someone told me (%s)" % cls["kind"],
            "links": [], "teachers": [who], "fuel": 0, "lesson_id": lid,
        })
        spec = drawing.spec(mid, text, [], "uncheckable", r.skill(), r.mood(now), "hearsay")
        credit = fuel.lesson_credit("uncheckable", 1.0, C.substance(text))
        gained = self._credit(who, now, credit, text)
        self.store.update_memory(mid, drawing=spec, fuel=gained)
        r.visited(now, "uncheckable")
        r.got_lesson(mid, topic_key, now)
        reply = self.say(cls["kind"] if cls["kind"] in ("opinion", "joke", "story") else "story", now, name)
        status = "uncheckable"
        if cls["kind"] == "opinion" and topic_key and len(topic.split()) <= 4:
            # he can't check a feeling, but he can still find out what it's about
            self.store.queue_add(lid, now)
            reply = self.say("looking_up", now, name, topic=topic)
            status = "looking"
        self.store.update_lesson(lid, status=status, verdict="uncheckable", memory_id=mid, reply=reply)
        return {"ok": True, "status": status, "reply": reply, "lesson_id": lid}

    def _looked_into(self, lesson, m, now):
        """An opinion's subject was looked up: keep the opinion as hearsay, add what he read.

        The verdict stays 'uncheckable' and no fuel is added: the feeling isn't verified.
        """
        try:
            res = self.research(lesson["topic"], now)
        except ResearchUnavailable:
            return False
        r = self.robot
        title = (res or {}).get("title") or lesson["topic"]
        if res and res.get("found"):
            v = factcheck.check(res.get("title", ""), {"kind": "fact", "claim": None}, res)
            fact = (res.get("description") or (v["facts"] or [""])[0])[:110].rstrip(".") + "."
            note = "someone's opinion. I can't check that part, but I read about %s." % title
            spec = drawing.spec(m["id"], m["text"], v["facts"], "uncheckable", r.skill(), r.mood(now), "hearsay")
            self.store.update_memory(m["id"], facts=v["facts"], sources=v["sources"], note=note, drawing=spec)
            reply = self.say("looked_up", now, lesson.get("name") or "", topic=title, fact=fact)
            self.store.event(now, "learned", "looked up %s" % title)
        else:
            reply = self.say("looked_up_nothing", now, lesson.get("name") or "", topic=title)
        self.store.update_lesson(lesson["id"], status="lookedup", reply=reply)
        return True

    def _credit(self, who, now, credit, text):
        """Apply the per-person soft cap and diversity bonus; route into stocks."""
        if credit <= 0:
            return 0.0
        day = day_key(now)
        before = self.store.contributor_day(who, day)["raw_credit"]
        self.store.contributor_add(who, day, credit=credit)
        distinct = max(1, self.store.distinct_contributors(day))
        gained = fuel.contributor_delta(before, credit, distinct)
        self.robot.add_fuel(gained, text)
        self.store.counter_add("fuel", day, gained)
        return gained

    # ------------------------------------------------------------ the research queue
    def process_queue(self, now=None, limit=config.RESEARCH_PER_TICK):
        now = now or time.time()
        done = 0
        for item in self.store.queue_due(now, limit):
            lesson = self.store.lesson(item["lesson_id"])
            if not lesson or not lesson.get("memory_id"):
                self.store.queue_done(item["lesson_id"])
                continue
            m = self.store.memory(lesson["memory_id"])
            if not m:
                self.store.queue_done(item["lesson_id"])
                continue
            if m["kind"] == "hearsay":
                if self._looked_into(lesson, m, now):
                    self.store.queue_done(item["lesson_id"])
                    done += 1
                else:
                    self.store.queue_retry(item["lesson_id"], item["attempts"] + 1,
                                           now + config.RETRY_MINUTES[min(item["attempts"], len(config.RETRY_MINUTES) - 1)] * 60)
                continue
            cls = C.classify(lesson["text"])
            try:
                res = self.research(lesson["topic"], now)
            except ResearchUnavailable as e:
                self._research_failed(item, lesson, m, now, e)
                continue
            self.store.queue_done(item["lesson_id"])
            self._conclude(lesson, m, cls, res, now)
            done += 1
        return done

    def _research_failed(self, item, lesson, m, now, err):
        attempts = item["attempts"] + 1
        delays = config.RETRY_MINUTES
        wait = delays[min(attempts - 1, len(delays) - 1)] * 60
        if err.retry_after:
            wait = max(wait, err.retry_after)
        self.store.queue_retry(item["lesson_id"], attempts, now + wait)
        if m["verdict"] == "pending":
            # store as unverified for now; it is checked again later and topped up
            credit = fuel.lesson_credit("unverified", 1.0, C.substance(lesson["text"]))
            gained = self._credit(lesson["contributor"], now, credit, lesson["text"])
            spec = drawing.spec(m["id"], m["text"], [], "unverified", self.robot.skill(),
                                self.robot.mood(now), m["kind"])
            self.store.update_memory(m["id"], verdict="unverified", fuel=gained, drawing=spec,
                                     note="I couldn't look this up yet. I'll try again later.")
            self.store.update_lesson(lesson["id"], status="unverified", verdict="unverified",
                                     reply=self.say("unverified", now))

    def _conclude(self, lesson, m, cls, res, now):
        r = self.robot
        judge = self.llm_judge(now)
        v = factcheck.check(lesson["text"], cls, res, judge)
        verdict = v["verdict"]
        who = lesson["contributor"]
        topic = m["topic"]
        title = (res or {}).get("title") or lesson.get("topic") or topic

        if verdict == "contradicted":
            # not stored as fact: a short-lived puzzle note, and he asks about it
            self.store.update_memory(m["id"], kind="puzzle", verdict="contradicted", confidence=v["confidence"],
                                     half_life_days=config.HALF_LIFE_DAYS["puzzle"], sources=v["sources"],
                                     facts=v["facts"], note=v["note"])
            if m.get("fuel"):
                fuel.remove(r.s["stocks"], m["fuel"])
                self.store.update_memory(m["id"], fuel=0)
            reply = self.say("contradicted", now, note=v["note"])
            gentle = self._gentle(lesson["text"], cls, res, "contradicted", now)
            if gentle:
                reply = (reply + " " + gentle)[:MAX_REPLY]
                self.store.update_memory(m["id"], note=gentle[:300])
            spec = drawing.spec(m["id"], m["text"], v["facts"], "contradicted", r.skill(), r.mood(now), "puzzle")
            self.store.update_memory(m["id"], drawing=spec)
            r.visited(now, "contradicted")
            self.store.update_lesson(lesson["id"], status="contradicted", verdict="contradicted", reply=reply)
            self.store.event(now, "confused", "confused about %s" % title)
            return

        kind = m["kind"]
        if verdict == "uncheckable":
            kind = "hearsay"
            self.store.update_memory(m["id"], kind=kind)
        correction_target = None
        if kind == "correction":
            correction_target = self._find_correctable(topic, m["id"])
        connects = self._connects(cls, m["id"])
        verdict_kind = verdict if verdict in config.HALF_LIFE_DAYS else \
            ("hearsay" if verdict == "uncheckable" else "fact")
        half = config.HALF_LIFE_DAYS["correction"] if kind == "correction" and verdict == "confirmed" else \
            config.HALF_LIFE_DAYS["fact" if verdict == "confirmed" else verdict_kind]
        spec = drawing.spec(m["id"], m["text"], v["facts"], verdict, r.skill(), r.mood(now), kind)
        credit = fuel.lesson_credit(verdict, self._novelty(topic, m["id"]), C.substance(lesson["text"]),
                                    correction=correction_target is not None and verdict in ("confirmed", "partly"),
                                    connects=connects is not None)
        already = m.get("fuel") or 0.0
        gained = self._credit(who, now, max(0.0, credit - already), lesson["text"]) if credit > already else 0.0
        links = [connects["id"]] if connects else []
        self.store.update_memory(m["id"], verdict=verdict, confidence=v["confidence"], half_life_days=half,
                                 sources=v["sources"], facts=v["facts"], note=v["note"], drawing=spec,
                                 fuel=already + gained, links=links)
        if correction_target:
            self.store.update_memory(correction_target["id"], superseded_by=m["id"])
        r.visited(now, verdict)
        r.got_lesson(m["id"], topic, now)

        name = lesson.get("name") or ""
        other = self._other(topic) if connects is None else connects["topic"]
        if verdict in ("confirmed", "partly", "unclear"):
            reply = self.say(verdict, now, name, other, note=v["note"] or title, title=title)
        else:
            reply = self.say("unfound", now, name, topic=topic)
        reply = self.say_more(reply, now, title if verdict != "uncheckable" else "")
        if verdict in ("confirmed", "partly", "unclear"):
            gentle = self._gentle(lesson["text"], cls, res, verdict, now)
            if gentle:
                reply = (reply + " " + gentle)[:MAX_REPLY]
                if verdict != "confirmed":
                    self.store.update_memory(m["id"], note=gentle[:300])
        if correction_target:
            reply = self.say("fixed_prefix") + reply
        if lesson.get("answer_to"):
            reply = self.say("answered_later") + reply
        belief = None
        if verdict in ("confirmed", "partly") and cls.get("claim") and cls["claim"]["relation"] == "is" \
                and not cls["claim"]["negated"] and kind == "fact":
            belief = self._misunderstand(m, cls["claim"], res, now)
        if belief:
            reply += self.say("belief", belief=belief)
        self.store.update_lesson(lesson["id"], status=verdict, verdict=verdict, reply=reply)
        self.store.event(now, "learned", "%s: %s (%s)" % (
            "checked" if verdict == "confirmed" else "noted", title, STATUS_TEXT.get(verdict, verdict)))

    def _gentle(self, text, cls, res, verdict, now):
        """Tell the teacher, kindly, what checked out, what didn't, and what he actually read.

        Rules by default (word matching against the fetched article, quoting its first
        sentence). With an AI key, the model may write the correction instead, from the
        source text only; its answer must pass the visitor-text filter, else rules.
        """
        x = factcheck.explain(text, cls, res)
        if not x:
            return ""
        rng = self.robot.rng
        pick = lambda key, **kw: rng.choice(voice.LINES[key]).format(**kw)
        if verdict == "confirmed":
            parts = []
            if len(x["off"]) >= 2 or (x["off"] and len(x["right"]) < 2):
                parts.append(pick("set_off", off=_and(x["off"])))   # the main fact checked out, a detail didn't
            if x["about"] and x["about"].lower() not in text.lower():
                parts.append(pick("set_about", title=x["title"], about=x["about"].rstrip(".")[:100]))
            return " ".join(parts)
        if self.llm and self.llm.enabled:
            out = self.llm.ask(factcheck.correction_prompt(text, res, verdict), "factcheck", day_key(now),
                               max_tokens=90, temperature=0.4)
            if out:
                out, _why = safety.check_text(out, 260)
                if out:
                    return out
        parts = []
        if x["right"] and verdict != "unclear":
            parts.append(pick("set_right", right=_and(x["right"])))
        if x["off"] and verdict != "contradicted":
            parts.append(pick("set_off", off=_and(x["off"])))
        if x["read"]:
            parts.append(pick("set_read", read=x["read"]))
        elif x["about"]:
            parts.append(pick("set_about", title=x["title"], about=x["about"].rstrip(".")))
        if verdict == "contradicted":
            parts.append(rng.choice(voice.LINES["set_kind"]))
        return " ".join(parts)

    def _novelty(self, topic, mid):
        """1.0 for a brand-new topic, 0.5 for a new fact about something he knows."""
        n = self.store.count_memories("topic=? AND id != ? AND kind IN ('fact','correction') "
                                      "AND verdict IN ('confirmed','partly')", (topic, mid))
        return 1.0 if n == 0 else 0.5

    def _find_correctable(self, topic, mid):
        rows = self.store.memories("topic=? AND id != ? AND superseded_by IS NULL AND "
                                   "(kind IN ('belief','puzzle') OR verdict IN ('unclear','partly','contradicted'))",
                                   (topic, mid), limit=1)
        return rows[0] if rows else None

    def _connects(self, cls, mid):
        """Does this lesson mention something he already knows about (another topic)?"""
        claim = cls.get("claim")
        if not claim:
            return None
        for w in content_words(claim["object"])[:5]:
            rows = self.store.memories("topic=? AND id != ? AND forgotten_at IS NULL AND kind IN ('fact','correction') "
                                       "AND verdict='confirmed'", (w, mid), limit=1)
            if rows:
                return rows[0]
        return None

    def _misunderstand(self, m, claim, res, now):
        """Sometimes he jumps to a silly conclusion: 'so a dog is a small horse?'.

        Happens when the new thing shares a category with something he knows.
        It gets rarer as he knows more.
        """
        r = self.robot
        known = r.active_count()
        p = 0.5 / (1 + known / 50.0)
        if r.rng.random() > p:
            return None
        cat = content_words(claim["object"])[-1:] if claim["object"] else []
        if not cat:
            return None
        rows = self.store.memories(
            "id != ? AND topic != ? AND kind='fact' AND verdict='confirmed' AND forgotten_at IS NULL AND normalized LIKE ?",
            (m["id"], m["topic"], "%" + cat[0] + "%"), order="RANDOM()", limit=1)
        if not rows:
            return None
        other = rows[0]["topic"]
        text = "a %s is a %s %s" % (m["topic"], r.rng.choice(ADJ), other)
        mid = self.store.add_memory({
            "kind": "belief", "verdict": "belief", "text": text, "topic": m["topic"],
            "normalized": normalize(text), "fingerprint": novelty.fingerprint(text), "confidence": 0.05,
            "base_strength": 1.0, "half_life_days": config.HALF_LIFE_DAYS["belief"], "hl_mult": 1,
            "created_at": now, "last_recalled_at": now, "teacher_hash": "", "teacher_name": "",
            "sources": [], "facts": ["my own guess, not checked"], "note": "a misunderstanding? correct me!",
            "links": [m["id"], rows[0]["id"]], "teachers": [], "fuel": 0,
        })
        spec = drawing.spec(mid, text, [], "belief", r.skill(), r.mood(now), "belief")
        self.store.update_memory(mid, drawing=spec)
        return text

    # ------------------------------------------------------------ admin helpers
    def wipe(self, mid, now):
        m = self.store.memory(mid)
        if not m:
            return False
        if m.get("fuel"):
            fuel.remove(self.robot.s["stocks"], m["fuel"])
        self.store.delete_memory(mid)
        self.store.x("UPDATE lessons SET hidden=1, memory_id=NULL WHERE memory_id=?", (mid,))
        self.store.admin_log(now, "wipe", mid)
        return True

    def override(self, mid, verdict, now):
        m = self.store.memory(mid)
        if not m or verdict not in config.VERDICT_WEIGHT and verdict != "contradicted":
            return False
        kind = m["kind"]
        if verdict == "contradicted":
            kind = "puzzle"
            if m.get("fuel"):
                fuel.remove(self.robot.s["stocks"], m["fuel"])
            self.store.update_memory(mid, fuel=0)
        elif kind == "puzzle":
            kind = "fact"
        spec = drawing.spec(mid, m["text"], m.get("facts") or [], verdict, self.robot.skill(), "content", kind)
        self.store.update_memory(mid, verdict=verdict, kind=kind, drawing=spec,
                                 note=(m.get("note") or "") + " [verdict set by admin]")
        self.store.x("UPDATE lessons SET verdict=?, status=? WHERE memory_id=?", (verdict, verdict, mid))
        self.store.admin_log(now, "override:" + verdict, mid)
        return True


def public_memory(m, now):
    """What the page may show about a memory (no hashes)."""
    return {
        "id": m["id"], "kind": m["kind"], "verdict": m["verdict"],
        "badge": STATUS_TEXT.get(m["verdict"], m["verdict"]) if m["kind"] != "dream" else "dream",
        "text": m["text"], "topic": m["topic"], "by": m.get("teacher_name") or ("Bozo" if m["kind"] in ("dream", "belief") else "a visitor"),
        "facts": (m.get("facts") or [])[:4], "sources": (m.get("sources") or [])[:3],
        "note": m.get("note") or "", "drawing": m.get("drawing"),
        "state": rack_state(m, now),
        "strength": round(strength(m, now), 2), "taught": m.get("times_taught") or 1,
        "core": (m.get("hl_mult") or 1) >= config.CORE_MEMORY_AT,
        "corrected": bool(m.get("superseded_by")),
        "at": m.get("racked_at") or m.get("created_at"),
        "tour": tour.lines(m, now),
    }


MAX_REPLY = 560


def _and(words):
    words = ["\u201c%s\u201d" % w for w in words]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]
