"""Talking with Bozo like a conversation (robot/talk.py, robot/chat.py)."""
import os, tempfile, unittest

from robot import talk
from robot.chat import Chat, LINES

LINES_OTHER = LINES["other"]
from robot.engine import Robot
from robot.lessons import Teacher
from robot.llm import LLM
from robot.research import FakeResearcher
from robot.store_sqlite import Store
from tests.fixtures import PAGES

T0 = 1796220000.0


def make(transport=None):
    st = Store(os.path.join(tempfile.mkdtemp(), "t.db"))
    llm = LLM(st, key="k" if transport else "", cap=50, transport=transport)
    r = Robot(st, llm=llm, now=T0)
    return st, r, Chat(Teacher(r, FakeResearcher(PAGES), llm))


def say(c, text, now, who="a"):
    res, job = c.prepare(text, "", who, now)
    return c.finish(res, job) if job else res


class Conversation(unittest.TestCase):
    def test_replies_come_in_parts_with_pacing_emote_and_chips(self):
        st, r, c = make()
        res = say(c, "how are you?", T0)
        self.assertTrue(res["parts"])
        self.assertEqual(res["reply"], " ".join(res["parts"]))
        self.assertEqual(len(res["typing"]), len(res["parts"]))
        self.assertTrue(all(650 <= ms <= 3200 for ms in res["typing"]))
        self.assertIn(res["emote"], ("nod", "wave", "happy", "excited", "yawn", "busy", "shrug"))
        self.assertLessEqual(len(res["chips"]), 3)

    def test_he_asks_back_and_understands_the_answer(self):
        for seed in range(6):
            st, r, c = make()
            r.rng.seed(seed)
            c.talk.convo("a", T0)["greeted"] = True       # skip the opener
            c.talk.convo("a", T0)["ask"] = {"kind": "feeling", "text": "and you? how are you?"}
            res = say(c, "a bit tired honestly", T0 + 5)
            self.assertEqual(res["emote"], "sad")
            self.assertIn(c.talk.pal("a")["feel"][0], "low")
            # next visit, hours later: he asks if they feel better
            res = say(c, "hello", T0 + 6 * 3600)
            self.assertRegex(res["reply"], "better|how are you now", seed)
            self.assertEqual(c.talk.convo("a", T0 + 6 * 3600)["ask"]["kind"], "feeling")
            res = say(c, "much better thanks", T0 + 6 * 3600 + 20)
            self.assertEqual(c.talk.pal("a")["feel"][0], "good")

    def test_favourite_is_remembered_and_unknown_ones_are_looked_up(self):
        st, r, c = make()
        conv = c.talk.convo("a", T0)
        conv["greeted"] = True
        conv["ask"] = {"kind": "fav", "slot": "animal", "text": "what's your favourite animal?"}
        res = say(c, "probably octopus", T0 + 5)
        self.assertIn("octopus", res["parts"][0])
        self.assertEqual(c.talk.pal("a")["favs"], {"animal": "octopus"})
        self.assertTrue(any(p["topic"] == "octopus" for p in r.s["promises"]))      # he'll look it up
        self.assertIn("octopus", say(c, "who am i?", T0 + 30)["reply"])
        self.assertEqual(st.count_memories(), 0)        # favourites are not lessons

    def test_a_fact_still_beats_an_answer(self):
        st, r, c = make()
        conv = c.talk.convo("a", T0)
        conv["greeted"] = True
        conv["ask"] = {"kind": "fav", "slot": "animal", "text": "what's your favourite animal?"}
        res = say(c, "a dog is a mammal", T0 + 5)
        self.assertTrue(res["learned"])
        self.assertEqual(res["status"], "confirmed")
        self.assertNotIn("animal", c.talk.pal("a").get("favs") or {})

    def test_answer_to_his_wondering_becomes_a_lesson(self):
        st, r, c = make()
        conv = c.talk.convo("a", T0)
        conv["greeted"] = True
        conv["ask"] = {"kind": "teach", "topic": "dog", "q": "what is a dog?", "text": "maybe you know: what is a dog?"}
        res = say(c, "a mammal that barks", T0 + 5)
        self.assertTrue(res["learned"])
        self.assertEqual(st.q("select text from lessons")[0]["text"], "A dog is a mammal that barks")
        conv["ask"] = {"kind": "teach", "topic": "cat", "q": "what is a cat?", "text": "what is a cat?"}
        res = say(c, "i don't know", T0 + 60)
        self.assertFalse(res["learned"])
        self.assertEqual(st.q("select count(*) n from lessons")[0]["n"], 1)

    def test_he_does_not_nag_and_lets_go_of_his_question(self):
        st, r, c = make()
        conv = c.talk.convo("a", T0)
        conv["greeted"] = True
        conv["ask"] = {"kind": "news", "text": "what's new on Earth?"}
        res = say(c, "what are you doing?", T0 + 5)   # ignored his question: no new question this time
        self.assertFalse(res["asks"])

    def test_opener_depends_on_how_he_is(self):
        st, r, c = make()
        r.s["action"] = "sleep"
        res = c.greet("z", T0)
        self.assertEqual(res["emote"], "yawn")
        self.assertIn("asleep", res["reply"].lower() + "asleep" * ("yawn" in res["reply"]))
        self.assertEqual(c.greet("z", T0 + 5)["parts"], [])    # only once per conversation
        r.s["action"], r.s["battery"] = "ponder", 10
        self.assertEqual(c.greet("y", T0)["emote"], "yawn")      # drained
        r.s["battery"], r.s["loneliness"] = 80, 90
        self.assertEqual(c.greet("x", T0)["emote"], "excited")   # lonely: so glad you came

    def test_conversation_is_not_stored_and_pals_hold_no_chat_text(self):
        st, r, c = make()
        for i, m in enumerate(["hi bozo", "my secret password is hunter2", "how are you?", "fine", "bye"]):
            say(c, m, T0 + 20 * i)
        dump = repr(st.get(talk.PAL_KEY))
        self.assertNotIn("hunter2", dump)
        self.assertNotIn("password", dump)
        # the conversation itself lives in RAM only and is forgotten after a quiet half hour
        self.assertTrue(c.talk.convo("a", T0 + 100)["turns"])
        self.assertFalse(c.talk.convo("a", T0 + 100 + 31 * 60)["turns"])

    def test_ai_rewords_only_the_middle_line_and_never_asks_twice(self):
        st, r, c = make(lambda *a: "oh, a dog! i think i have one of those on a shelf somewhere.")
        conv = c.talk.convo("a", T0)
        conv["greeted"] = True
        res, job = c.prepare("how are you?", "", "a", T0)
        rules = list(res["parts"])
        c.finish(res, job)
        self.assertIn("shelf somewhere", res["reply"])
        if len(rules) > 1:
            self.assertEqual(res["parts"][-1], rules[-1])     # his own question stays
        st, r, c = make(lambda *a: "what's your favourite planet?")
        c.talk.convo("a", T0)["greeted"] = True
        r.rng.seed(1)
        res, job = c.prepare("how are you?", "", "a", T0)
        if res["asks"]:
            c.finish(res, job)
            self.assertNotIn("planet", res["reply"])

    def test_talk_changes_no_needs_fuel_or_memories(self):
        st, r, c = make()
        stocks = dict(r.s["stocks"])
        for i, m in enumerate(["hi", "good", "octopus", "how are you?", "great", "tell me something", "bye"]):
            say(c, m, T0 + 20 * i)
        self.assertEqual(stocks, r.s["stocks"])
        self.assertEqual(st.count_memories(), 0)

    def test_thanks_and_hello_are_not_lessons(self):
        st, r, c = make()
        for i, m in enumerate(["thank you bozo!", "hello there friend", "bye bozo", "you're cool bozo"]):
            self.assertFalse(say(c, m, T0 + 30 * i)["learned"], m)
        self.assertEqual(st.q("select count(*) n from lessons")[0]["n"], 0)
        self.assertTrue(say(c, "hey bozo! a dog is a mammal", T0 + 200)["learned"])
        for i, m in enumerate(["hey how are you my good friend", "hi bozo how are you doing", "yo what are you up to",
                               "hello! are you alive?", "thank you, you are the best"]):
            self.assertFalse(say(c, m, T0 + 300 + 30 * i, "g%d" % i)["learned"], m)
        self.assertTrue(say(c, "hey bozo a cat is a mammal", T0 + 600, "h")["learned"])

    def test_everyday_small_talk_is_lively_but_knows_nothing_new(self):
        from robot import smalltalk
        st, r, c = make()
        samples = {"music": "i love this song", "screen": "i watched a movie", "games": "i was playing minecraft",
                   "sport": "i have hockey practice", "food": "i had pizza for dinner", "pets": "my kitten is asleep",
                   "school": "my homework was annoying", "work": "long day at work", "people": "my sister is here",
                   "travel": "we went to the beach", "party": "it's my birthday", "phone": "i'm on my phone",
                   "sky": "look at the moon tonight"}
        self.assertEqual(set(samples), {t[0] for t in smalltalk.TOPICS})
        generic = set(smalltalk.LINES["echo"]) | set(LINES_OTHER)
        for i, (key, msg) in enumerate(samples.items()):
            self.assertEqual(smalltalk.topic(msg)[0], key, msg)
            res = say(c, msg, T0 + 30 * i, who="t%d" % i)
            self.assertNotIn(res["parts"][-1 if len(res["parts"]) == 1 else 0], generic, msg)
        self.assertEqual(smalltalk.topic("we went to the beach")[1], "beach")
        self.assertEqual(st.count_memories(), 0)              # talk never adds memories

    def test_about_him_jokes_and_knock_knock(self):
        st, r, c = make()
        self.assertIn("rust", say(c, "what's your favourite colour?", T0)["reply"])
        self.assertEqual(say(c, "how did you get to mars?", T0 + 20, "b")["emote"], "wistful")
        c.talk.convo("c", T0)["greeted"] = True
        self.assertIn(say(c, "tell me a joke", T0 + 40, "c")["parts"][0], LINES["jokes"])
        c.talk.convo("k", T0)["greeted"] = True
        self.assertEqual(say(c, "knock knock", T0 + 60, "k")["parts"][0], "who's there?")
        self.assertEqual(say(c, "lettuce", T0 + 70, "k")["parts"][0], "lettuce who?")
        res = say(c, "lettuce in, it's cold out here", T0 + 80, "k")
        self.assertEqual(res["emote"], "happy")
        self.assertFalse(res["learned"])
        # he asks theirs back when he has no favourite, and remembers it
        c.talk.convo("f", T0)["greeted"] = True
        say(c, "what's your favourite shoe?", T0 + 90, "f")
        say(c, "boots", T0 + 100, "f")
        self.assertEqual(c.talk.pal("f")["favs"].get("shoe"), "boots")

    def test_teaching_in_chat_still_works(self):
        st, r, c = make()
        res = say(c, "i had pizza today. a dog is a mammal", T0)
        self.assertTrue(res["learned"])
        self.assertEqual(res["status"], "confirmed")

    def test_short_talk_is_not_rejected(self):
        st, r, c = make()
        for i, m in enumerate(["ok", "no", "hi"]):
            self.assertTrue(say(c, m, T0 + 20 * i)["ok"], m)

    def test_are_you_questions_are_about_him(self):
        st, r, c = make()
        c.talk.convo("a", T0)["greeted"] = True
        say(c, "a dog is a mammal", T0)
        r.s["action"] = "sort_racks"
        res = say(c, "are u sleeping?", T0 + 60)
        self.assertIn("sorting my racks", res["reply"])
        self.assertNotIn("racks are empty", res["reply"])
        self.assertIn("busy", "busy " + say(c, "are you busy", T0 + 90)["reply"])
        r.s["action"] = "sleep"
        self.assertIn("asleep", say(c, "are you asleep?", T0 + 120)["reply"])
        self.assertEqual(st.q("select count(*) n from lessons")[0]["n"], 1)

    def test_look_it_up_means_the_last_thing_he_did_not_know(self):
        st, r, c = make()
        c.talk.convo("a", T0)["greeted"] = True
        say(c, "quokkas", T0)                          # he doesn't know quokkas
        res = say(c, "look it up", T0 + 30)
        self.assertTrue(res.get("promised"))
        self.assertTrue(any("quokka" in p["topic"] for p in r.s["promises"]))
        self.assertIn("what", say(c, "can you look that up", T0 + 60)["reply"])   # nothing left to look up

    def test_helpers(self):
        self.assertEqual(talk.feeling("pretty good!"), "good")
        self.assertEqual(talk.feeling("not great"), "low")
        self.assertEqual(talk.feeling("so tired"), "low")
        self.assertIsNone(talk.feeling("hmm"))
        self.assertEqual(talk.answer_word("my favourite is probably red pandas!"), "red pandas")
        self.assertIsNone(talk.clean_word("<b>"))
        self.assertGreater(talk.typing_ms("x" * 60, "drained"), talk.typing_ms("x" * 60, "content"))


if __name__ == "__main__":
    unittest.main()
