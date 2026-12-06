"""Twenty more things (added 2026-12-06): him (asking, collections, fears, birthdays, reading and his
notebook, bad days, upgrades, nicknames) and his world (workshop and projects, Nimbus scenes, buried
things, the night sky, mail, the beetle-bot, market day, places, signals). The owner's rule is that all
of it grows slowly, so most tests check the caps and calendars as well as the feature. No network."""
import json
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot import (asking, badday, beetle, birthdays, buried, collection, config, fears, life, mail, market, nicknames,
                   nimbus_talk, places, reading, signals, stars, upgrades, workshop)
from robot.chat import Chat
from robot.engine import day_key
from tests.fixtures import synthetic
from tests.test_robot import T0, make, teach

DAY = 86400


def aged(days, now=T0):
    """A robot that woke up `days` days before `now`."""
    st, r, t = make()
    r.s["born_at"] = r.s["life_since"] = now - days * DAY
    return st, r, t


class Collections(unittest.TestCase):
    def test_at_most_one_find_a_day_and_a_full_shelf_keeps_the_best(self):
        _, r, _ = make()
        r.rng = random.Random(3)
        found = [collection.find(r, "explore", T0 + i * 60) for i in range(200)]
        self.assertEqual(sum(1 for x in found if x), config.COLLECT_PER_DAY)
        for i in range(config.SHELF_MAX + 10):
            collection.add(r, T0, "rock", shine=i / 100.0)
        shelf = collection.shelf(r.s)
        self.assertEqual(len(shelf), config.SHELF_MAX)
        self.assertGreaterEqual(min(x["shine"] for x in shelf), 0.1)
        self.assertIsNone(collection.add(r, T0, "rock", shine=0.0))     # duller than all of them: put back

    def test_public_groups(self):
        _, r, _ = make()
        collection.add(r, T0, "rock", "a red pebble")
        collection.add(r, T0, "keepsake", "a kazoo", "mail")
        out = collection.public(r.s)
        self.assertEqual([g["kind"] for g in out["groups"]], ["rock", "keepsake"])


class Fears(unittest.TestCase):
    def test_a_storm_scares_him_he_holds_his_comfort_and_gets_a_little_braver(self):
        _, r, _ = make()
        r.s["action"] = "tinker"
        before = fears.fears(r.s)["storms"]
        fears.step(r, T0, 1, 0.6, False)
        self.assertEqual(r.s["scared"], "storms")
        self.assertEqual(r.mood(T0), "scared")
        self.assertIn("bell", fears.comfort(r.s))
        fears.step(r, T0 + 20 * 60, 1, 0.0, False)
        self.assertIsNone(r.s["scared"])
        self.assertEqual(fears.fears(r.s)["storms"], before - config.FEAR_BRAVER)
        fears.step(r, T0 + 3600, 1, 0.6, False)                   # the same day again: no braver
        fears.step(r, T0 + 2 * 3600, 1, 0.0, False)
        self.assertEqual(fears.fears(r.s)["storms"], before - config.FEAR_BRAVER)
        for i in range(1, 500):      # braver over many stormy days, never fearless
            fears.step(r, T0 + i * DAY, 1, 0.6, False)
            fears.step(r, T0 + i * DAY + 3600, 1, 0.0, False)
        self.assertTrue(config.FEAR_MIN <= fears.fears(r.s)["storms"] <= config.FEAR_SCARED_FROM)   # not scared any more

    def test_a_big_storm_sends_him_to_shelter(self):
        _, r, _ = make()
        self.assertEqual(fears.score(r.s, 0.2), -9)
        self.assertGreater(fears.score(r.s, 0.8), 1.0)

    def test_the_comfort_thing_is_his_favourite_find(self):
        _, r, _ = make()
        collection.add(r, T0, "rock", "a rock shaped like a heart", shine=0.99)
        self.assertIn("heart", fears.comfort(r.s))


class Birthdays(unittest.TestCase):
    def test_found_day_once_a_year(self):
        _, r, _ = make()
        r.s["born_at"] = T0 - 365 * DAY
        if birthdays.found_years(r.s, T0) == 0:      # leap years: try the next day
            r.s["born_at"] = T0 - 366 * DAY
        self.assertEqual(birthdays.found_years(r.s, T0), 1)
        birthdays.step(r, T0)
        self.assertTrue(birthdays.party_today(r.s, T0))
        self.assertEqual(birthdays.found_years(r.s, T0 + DAY), 0)

    def test_meeting_day(self):
        st, r, _ = make()
        st.x("INSERT INTO visits (hash, day) VALUES (?,?)", ("v1", day_key(T0 - 100 * DAY)))
        self.assertIn("100 days", birthdays.met_line(st, "v1", T0))
        self.assertEqual(birthdays.met_line(st, "v1", T0 + 5 * DAY), "")


class Reading(unittest.TestCase):
    def test_one_step_a_week_at_most_however_much_he_is_taught(self):
        _, r, t = make(pages=synthetic(100))
        for i in range(60):
            teach(t, "Thing%d is a %s" % (i, ["animal", "city", "planet", "song", "tree", "machine", "river", "book", "food", "star"][i % 10]), who="v%d" % i)
        r.sort(T0)
        self.assertGreater(reading.known_words(r.store), config.READ_WORDS_FOR[2])
        r.s["born_at"] = r.s["life_since"] = T0 - 30 * DAY
        reading.state(r.s)["raised_at"] = T0 - 30 * DAY
        reading.nightly(r, T0)
        self.assertEqual(reading.state(r.s)["level"], 1)
        reading.nightly(r, T0 + DAY)
        self.assertEqual(reading.state(r.s)["level"], 1)        # not yet: a week between steps
        reading.nightly(r, T0 + config.READ_STEP_DAYS * DAY)
        self.assertEqual(reading.state(r.s)["level"], 2)

    def test_spelling_gets_better(self):
        rng = random.Random(1)
        text = "today somebody taught me about elephants and mountains and telephones"
        self.assertEqual(reading.childify(text, config.READ_LEVELS, rng), text)
        self.assertNotEqual(reading.childify(text, 0, rng), text)

    def test_notebook_line_every_night(self):
        _, r, t = make()
        teach(t, "a dog is a mammal")
        line = reading.nightly(r, T0 + 3600)
        self.assertTrue(line)
        self.assertLessEqual(len(line), 100)
        self.assertEqual(len(r.s["notebook"]), 1)


class BadDays(unittest.TestCase):
    def test_grumpy_until_cheered_up(self):
        _, r, _ = aged(10)
        r.s["action"] = "tinker"
        r.s["bad"] = {"day": day_key(T0), "on": True, "cheers": 0, "by": {}, "lifted": None}
        if badday.active(r.s, T0):
            self.assertEqual(r.mood(T0), "grumpy")
            badday.cheer(r, "v1", T0)
            badday.cheer(r, "v1", T0)
            self.assertIn(badday.cheer(r, "v1", T0), badday.STILL)    # the same visitor only counts twice
            badday.cheer(r, "v2", T0)
            self.assertFalse(badday.active(r.s, T0))
            self.assertNotEqual(r.mood(T0), "grumpy")

    def test_chat_cheers_him_up(self):
        st, r, t = aged(10)
        chat = Chat(t)
        r.s["action"] = "tinker"
        r.s["bad"] = {"day": day_key(T0), "on": True, "cheers": 0, "by": {}, "lifted": None}
        if not badday.active(r.s, T0):
            self.skipTest("T0 is after BAD_DAY_ENDS here")
        chat.prepare("cheer up bozo!", "", "v1", T0)
        self.assertEqual(r.s["bad"]["cheers"], 1)

    def test_about_one_day_in_fourteen(self):
        _, r, _ = aged(10)
        r.rng = random.Random(5)
        n = 0
        for i in range(1000):
            r.s.pop("bad", None)
            n += badday._today(r, T0 + i * DAY)["on"]
        self.assertTrue(30 < n < 120, n)


class Upgrades(unittest.TestCase):
    def test_a_vote_opens_late_closes_and_the_next_waits_three_weeks(self):
        _, r, _ = aged(0)
        upgrades.step(r, T0 + 3 * DAY)
        self.assertIsNone(upgrades.st(r.s)["vote"])            # not before day 10
        t = T0 + config.UPGRADE_FIRST_DAY * DAY
        upgrades.step(r, t)
        v = upgrades.st(r.s)["vote"]
        self.assertEqual(len(v["options"]), 3)
        k = v["options"][1]
        self.assertTrue(upgrades.vote(r, "v1", k, t)[0])
        self.assertFalse(upgrades.vote(r, "v1", k, t)[0])      # one vote each
        self.assertFalse(upgrades.vote(r, "v2", "rocket_boots", t)[0])
        upgrades.step(r, t + config.UPGRADE_VOTE_DAYS * DAY)
        self.assertTrue(upgrades.has(r.s, k))
        upgrades.step(r, t + (config.UPGRADE_VOTE_DAYS + 5) * DAY)
        self.assertIsNone(upgrades.st(r.s)["vote"])            # three weeks between
        upgrades.step(r, t + (config.UPGRADE_VOTE_DAYS + config.UPGRADE_EVERY_DAYS) * DAY)
        self.assertIsNotNone(upgrades.st(r.s)["vote"])

    def test_no_votes_he_picks(self):
        _, r, _ = aged(30)
        upgrades.step(r, T0)
        upgrades.step(r, T0 + config.UPGRADE_VOTE_DAYS * DAY)
        h = upgrades.st(r.s)["have"]
        self.assertEqual(len(h), 1)
        self.assertEqual(h[0]["by"], "himself")

    def test_wheels_slow_tread_wear(self):
        _, r, _ = make()
        r.s["upgrades"] = {"have": [{"key": "wheels", "at": T0, "by": "visitors"}], "vote": None, "next_at": T0}
        self.assertLess(life.wear(r.s, {"treads": 1.0}, 0)["treads"], 1.0)


class Nicknames(unittest.TestCase):
    def test_visitor_nickname_needs_familiarity_and_never_changes(self):
        st, r, _ = make()
        self.assertEqual(nicknames.visitor(r, "v1"), ("", False))
        for i in range(config.FAMILIAR_DAYS):
            st.x("INSERT INTO visits (hash, day) VALUES (?,?)", ("v1", day_key(T0 - i * DAY)))
        nick, new = nicknames.visitor(r, "v1")
        self.assertTrue(nick and new)
        self.assertEqual(nicknames.visitor(r, "v1"), (nick, False))
        self.assertEqual(nicknames.for_visitor("v1"), nick)

    def test_pip_and_shelf_things(self):
        _, r, _ = aged(1)
        nicknames.step(r, T0)
        self.assertFalse(r.s["pet"].get("nick"))
        r.s["born_at"] = r.s["life_since"] = T0 - config.NICK_PIP_DAY * DAY
        collection.add(r, T0 - 5 * DAY, "rock", "a red pebble")
        nicknames.step(r, T0)
        self.assertIn(r.s["pet"]["nick"], nicknames.PIP)
        self.assertIn(r.s["shelf"][0]["nick"], nicknames.THING["rock"])


class Asking(unittest.TestCase):
    def test_he_asks_about_a_shaky_lesson_and_remembers_the_answer_without_changing_the_verdict(self):
        st, r, t = make()
        teach(t, "a dog is a mammal")
        m = st.memories("kind='fact'")[0]
        st.update_memory(m["id"], verdict="partly")
        chat = Chat(t)
        r.rng = random.Random(1)
        config_chance = config.CHECK_ASK_CHANCE
        config.CHECK_ASK_CHANCE = 1.0
        try:
            ask = asking.pick(r, "v9", T0)
            self.assertEqual(ask["kind"], "check")
            self.assertIn("mammal", ask["text"])
            c = chat.talk.convo("v9", T0)
            c["ask"] = ask
            res, _ = chat.prepare("yes", "", "v9", T0 + 60)
            self.assertTrue(res["ok"])
            ch = r.s["checks"][str(m["id"])]
            self.assertEqual(ch["yes"], 1)
            self.assertEqual(st.memory(m["id"])["verdict"], "partly")       # opinions never change a verdict
            self.assertIsNone(asking.pick(r, "v9", T0 + DAY))               # he won't ask the same visitor again
            self.assertEqual(asking.public(r)[0]["yes"], 1)
        finally:
            config.CHECK_ASK_CHANCE = config_chance


class Workshop(unittest.TestCase):
    def test_a_swing_takes_days_not_hours(self):
        _, r, _ = aged(10)
        w = workshop.st(r.s)
        w["found"], w["scrap"] = True, 10
        day_start = T0 - (T0 % DAY) + 9 * 3600 - 3600 * 0     # roughly morning; open hours checked below
        t = day_start
        days = 0
        while not workshop.built(r.s, "swing") and days < 30:
            for _ in range(4):           # he tries to work all day long
                if workshop.can_work(r.s, t):
                    r.s["action"] = "workshop"
                    workshop.start(r, t)
                    for _m in range(60):
                        workshop.step(r, t, 1)
                    workshop.finish(r, t)
                t += 3 * 3600
            t = day_start + (days + 1) * DAY
            days += 1
        self.assertTrue(workshop.built(r.s, "swing"))
        self.assertGreaterEqual(days, 240 // config.WORKSHOP_MIN_PER_DAY)


class Places(unittest.TestCase):
    def test_slow_steps_and_the_caves_need_a_light(self):
        _, r, _ = aged(10)
        p = places.st(r.s)
        p["_going"] = "caves"
        for i in range(30):
            p["_going"] = "caves"
            places.finish(r, T0 + i * DAY)
        self.assertEqual(p["caves"]["step"], 2)                   # stuck at the dark part
        self.assertIn("light", places.public(r.s)["places"][1]["stuck"])
        r.s["upgrades"] = {"have": [{"key": "headlamp", "at": T0, "by": "visitors"}], "vote": None, "next_at": T0}
        n = 0
        while p["caves"]["step"] < 3:
            p["_going"] = "caves"
            places.finish(r, T0 + (40 + n) * DAY)
            n += 1
        self.assertEqual(n, places.looks_for(2))

    def test_one_trip_a_day(self):
        _, r, _ = aged(10)
        r.s["battery"] = 90
        self.assertTrue(places.can_go(r.s, T0, True, 0))
        places.start(r, T0)
        self.assertFalse(places.can_go(r.s, T0 + 3600, True, 0))
        self.assertFalse(places.can_go(r.s, T0, False, 0))       # never at night


class Sky(unittest.TestCase):
    def test_one_star_a_night_and_constellations(self):
        _, r, _ = make()
        r.rng = random.Random(2)
        orig = stars.clear_night
        stars.clear_night = lambda t, storm: True
        old = config.STAR_CHANCE
        config.STAR_CHANCE = 1.0
        try:
            t = T0
            got = [stars.finish(r, t + i * 60, 0) for i in range(30)]
            self.assertEqual(sum(1 for x in got if x), 1)
            for n in range(1, 12):
                stars.finish(r, t + n * DAY, 0)
            sky = stars.public(r.s)
            self.assertEqual(len(sky["stars"]), 12)
            self.assertEqual(len(sky["groups"]), 2)
        finally:
            stars.clear_night = orig
            config.STAR_CHANCE = old

    def test_signals_are_months_apart(self):
        _, r, _ = aged(30)
        orig = stars.clear_night
        stars.clear_night = lambda t, storm: True
        old = config.SIGNAL_CHANCE
        config.SIGNAL_CHANCE = 1.0
        try:
            heard = 0
            for d in range(0, 100):
                if signals.finish(r, T0 + d * DAY, 0):
                    heard += 1
            self.assertLessEqual(heard, 100 // config.SIGNAL_GAP_DAYS + 1)
            self.assertEqual(signals.public(r.s)["heard"][-1]["text"], signals.CLUES[0])
        finally:
            stars.clear_night = orig
            config.SIGNAL_CHANCE = old


class Mail(unittest.TestCase):
    def test_mail_comes_every_week_or_two(self):
        _, r, _ = aged(0)
        r.rng = random.Random(4)
        got = [d for d in range(120) if mail.step(r, T0 + d * DAY, True, 0)]
        self.assertGreaterEqual(got[0], config.MAIL_FIRST_DAY)
        gaps = [b - a for a, b in zip(got, got[1:])]
        self.assertTrue(all(config.MAIL_GAP_DAYS[0] <= g <= config.MAIL_GAP_DAYS[1] + 1 for g in gaps), gaps)
        for m in r.s["mail"]["box"]:
            self.assertNotIn("Earth", m["text"])          # never says who or where it's from


class Beetle(unittest.TestCase):
    def test_found_fed_wanders_off_and_comes_back(self):
        _, r, _ = aged(20)
        old = config.BEETLE_FIND_CHANCE
        config.BEETLE_FIND_CHANCE = 1.0
        try:
            self.assertTrue(beetle.find(r, "wander", T0))
        finally:
            config.BEETLE_FIND_CHANCE = old
        b = r.s["beetle"]
        b["hunger"] = 60
        self.assertTrue(beetle.feed(r, "tinker", T0))
        self.assertEqual(b["hunger"], 0)
        b["hunger"], b["happy"] = 100, 5
        r.s["action"] = "tinker"
        beetle.step(r, T0, 1, False)
        self.assertEqual(b["doing"], "away")
        beetle.step(r, T0 + DAY, 1, False)
        self.assertEqual(b["doing"], "follow")


class Market(unittest.TestCase):
    def test_about_one_day_in_ten_and_he_trades(self):
        n = sum(market.is_market_day(T0 + d * DAY) for d in range(365))
        self.assertTrue(20 < n < 60, n)
        _, r, _ = make()
        r.s["coins"] = 20
        trades = market.start(r, T0)
        self.assertLessEqual(len(trades), config.MARKET_TRADES)
        self.assertTrue(trades)
        self.assertLess(r.s["coins"], 20)


class Storms(unittest.TestCase):
    def test_a_storm_buries_something_and_he_digs_it_up(self):
        _, r, _ = make()
        collection.add(r, T0, "rock", "a red pebble")
        r.rng = random.Random(1)
        old = (config.BURY_CHANCE, config.UNBURY_CHANCE)
        config.BURY_CHANCE, config.UNBURY_CHANCE = 1.0, 1.0
        try:
            buried.storm_over(r, T0, "regional")
            self.assertTrue(buried.st(r.s)["under"])
            n = len(buried.st(r.s)["under"])
            buried.find(r, "wander", T0 + DAY)
            self.assertEqual(len(buried.st(r.s)["under"]), n - 1)
        finally:
            config.BURY_CHANCE, config.UNBURY_CHANCE = old


class NimbusScenes(unittest.TestCase):
    def test_a_visit_leaves_a_transcript(self):
        _, r, _ = make()
        r.s["neighbour"]["met"] = True
        nimbus_talk.record(r, T0, False)
        sc = nimbus_talk.public(r.s)
        self.assertEqual(len(sc), 1)
        self.assertGreaterEqual(len(sc[0]["lines"]), 4)
        for who, text in sc[0]["lines"]:
            self.assertIn(who, ("Bozo", "Nimbus", ""))
            self.assertNotIn("{n}", text)


class Engine(unittest.TestCase):
    def test_a_bozo_who_was_already_running_gets_the_new_things_slowly_too(self):
        st, r, _ = make()
        r.s["born_at"] = T0 - 60 * DAY
        r.s.pop("life_since")
        r.save()
        from robot.engine import Robot
        r2 = Robot(st, now=T0)
        self.assertEqual(r2.s["life_since"], T0)
        upgrades.step(r2, T0)
        self.assertIsNone(upgrades.st(r2.s)["vote"])           # not on the first day of the update
        self.assertFalse(mail.step(r2, T0 + DAY, True, 0))
        self.assertFalse(places.can_go(r2.s, T0, True, 0))


    def test_new_actions_and_life_in_the_long_run_never_touch_fuel(self):
        st, r, t = make()
        r.rng = random.Random(7)
        stocks = dict(r.s["stocks"])
        tt = T0
        seen = set()
        for _ in range(60 * 144):       # 60 days in 10-minute chunks
            tt += 600
            r._step(tt, 10)
            seen.add(r.s["action"])
        self.assertEqual(r.s["stocks"], stocks)                    # no visitors, no fuel
        for k in config.NEEDS:
            self.assertTrue(0 <= r.s[k] <= 100)
        self.assertTrue({"explore", "workshop"} <= seen, seen)
        self.assertLessEqual(reading.state(r.s)["level"], 60 // config.READ_STEP_DAYS)
        self.assertLessEqual(sum(places.st(r.s)[k]["step"] for k in places.ORDER), 14)
        self.assertLessEqual(len(workshop.st(r.s)["built"]), 4)
        self.assertLessEqual(len(upgrades.st(r.s)["have"]), 3)
        json.dumps(life.more(r, tt, "v1"))                         # the page's view is plain JSON


if __name__ == "__main__":
    unittest.main()
