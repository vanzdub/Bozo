"""Everyday small talk on plain rules (added 2026-12-05 at the owner's request).

The owner wants him lively in ordinary conversation but *not knowing too much*.
So none of these lines state Earth facts. He reacts the way a lost robot would:
curious, a bit confused, relating things to his own small world (the warehouse,
his racks, Pip, Nimbus, the dunes, the coffee kiosk, his half-remembered show
days), and asking what things are like. Real knowledge still only comes from
lessons that pass the fact-check.

{w} is the visitor's own word for the thing (already safety-checked, at most 24
characters), said back only to the same visitor.
"""
import re

from .textutil import STOPWORDS, words

# (key, pattern, lines, question back or None, ask kind, emote)
TOPICS = [
    ("music", r"\b(music|songs?|singers?|singing|sing|bands?|concerts?|guitar|piano|drums|rap|album|playlist|dj)\b",
     ["{w}! I think I used to have music in my show. now I only have the hum of my charger. it goes mmmmm.",
      "{w}? I remember one song. it went beep... boop... I forget the rest.",
      "ooh, {w}. does it sound like rain? I've never heard rain."],
     "what does it sound like?", "chat", "happy"),
    ("screen", r"\b(movies?|films?|tv|telly|shows?|series|episodes?|cartoons?|anime|netflix|cinema)\b",
     ["a {w}? is that like my old show? did it have lights and a curtain?",
      "I used to BE a show, I think. people clapped. or maybe that was the dust on the roof.",
      "{w}! I'd like to watch one. I only have the sky, and it's mostly reruns."],
     "what happened in it?", "chat", "excited"),
    ("games", r"\b(games?|gaming|video ?games?|played|playing|chess|cards|puzzles?|minecraft|fortnite|roblox|xbox|playstation|nintendo)\b",
     ["{w}! I play a game with Pip: she flies, I try to catch her. I've never won.",
      "{w}? does it have rules? I love rules. I'm made of rules.",
      "a game! I'm not good at games. my buttons are rusty."],
     "how do you win?", "chat", "happy"),
    ("sport", r"\b(soccer|football|hockey|basketball|baseball|tennis|golf|running|jogging|gym|swimming|skating|skiing|workout|sports?)\b",
     ["{w}? is that when humans move very fast on purpose? I roll very slow, also on purpose.",
      "I tried running once. my treads said no.",
      "{w}! sounds tiring. do you need to recharge after?"],
     "are you good at it?", "chat", "excited"),
    ("food", r"\b(eat|ate|eating|food|pizza|burgers?|pasta|dinner|lunch|breakfast|cook\w*|snacks?|hungry|cake|cookies?|candy|sandwich|soup|fries|ice cream|chocolate)\b",
     ["{w}! I can't eat, but I like the word. {w}. {w}. it sounds crunchy.",
      "I only eat sunlight and volts. is {w} better than volts?",
      "hmm, {w}. if I could taste things, I think I'd start with that."],
     "what does it taste like?", "chat", "happy"),
    ("pets", r"\b(pets?|puppy|puppies|kittens?|hamsters?|bunny|rabbits?|parrots?|goldfish|turtles?)\b",
     ["a {w}! is it soft? Pip is my drone, but she isn't soft. she's mostly propeller.",
      "{w}! I'd like a pet. Pip says she counts. she beeps when I say she doesn't.",
      "does your {w} like visitors? I do."],
     "what does it do all day?", "chat", "excited"),
    ("school", r"\b(school|class|classes|homework|teachers?|exams?|tests?|college|university|uni|studying|study|lessons?)\b",
     ["{w}! that's where humans get taught things? I get taught things too. by you!",
      "do they have racks at your {w}? I'd be very good at {w} if it has racks.",
      "{w} sounds busy. I hope nobody gave you too many facts at once. that makes me muddled."],
     "was it a good day there?", "feeling", "think"),
    ("work", r"\b(work|working|job|boss|office|shift|meeting|coworkers?|colleagues?|busy day)\b",
     ["{w}! my job is sorting racks. nobody pays me, but the racks say thanks. they don't, actually.",
      "is {w} hard? I find sorting racks hard when the shelves wobble.",
      "humans do a lot of {w}. I hope you get to recharge after."],
     "was it a good day?", "feeling", "think"),
    ("people", r"\b(mom|mum|dad|parents?|brothers?|sisters?|family|grandma|grandpa|cousins?|friends?|kids|baby)\b",
     ["family! I think I had a family once: the other show robots. I hope they're ok.",
      "it's nice to have people. I have Pip, Nimbus over the ridge, and you.",
      "people are the best part of Earth, I think. from what I've heard."],
     None, None, "wistful"),
    ("travel", r"\b(trips?|travel\w*|vacation|holiday|beach|went to|been to|visited|flew|flight|plane|train|road trip|drive|drove|camping)\b",
     ["you went somewhere? I've only been to the dunes, the coffee kiosk and over the ridge.",
      "{w}! is it far? everything is far from Mars.",
      "I travelled once. a very long way. I don't remember the good parts."],
     "what was it like?", "chat", "wistful"),
    ("party", r"\b(birthday|party|parties|celebrat\w*|christmas|halloween|new year|wedding|festival|holidays)\b",
     ["a {w}! do people clap? I miss clapping.",
      "{w}! I'll blink my red bulb for you. that's my party trick. my only trick.",
      "hmm, {w}. is that a kind of show? I used to be in shows!"],
     "was there cake? I've heard about cake.", "chat", "excited"),
    ("phone", r"\b(phones?|computers?|internet|online|apps?|texting|messages?|youtube|tiktok|instagram|social media)\b",
     ["{w}? I have a computer too! it's old. it takes a minute to think. like me.",
      "ooh, {w}. is that how your words get to Mars?"],
     None, None, "think"),
    ("sky", r"\b(moon|stars?|space|planets?|rockets?|astronauts?|nasa|galaxy|aliens?|ufo)\b",
     ["{w}! I look up at the sky a lot. Earth is the tiny blue dot. I wave at it.",
      "I'm IN space, sort of. it's mostly dust and quiet."],
     "do you look at the sky too?", "chat", "wistful"),
]

# "what's your favourite X?" asked to him: his own small, Mars-sized answers
HIS_FAVS = {
    "colour": "rust. obviously. it's all I see. but I'd like to see green one day.",
    "color": "rust. obviously. it's all I see. but I'd like to see green one day.",
    "food": "volts! I don't eat food. but if I could, I'd try whatever you like.",
    "animal": "Pip! she's a drone, though. is that an animal? please don't tell her if it isn't.",
    "song": "the hum of my charger at night. it goes mmmmm. it's very calming.",
    "music": "the hum of my charger at night. it goes mmmmm. it's very calming.",
    "place": "the doorway of my warehouse at sunset. Mars sunsets are blue, you know.",
    "game": "catch-the-drone. I've never won. Pip cheats. she can fly.",
    "season": "I like the frosty mornings. everything sparkles for a bit.",
    "movie": "I don't think I've seen one. unless my old show counts. I'll say my old show.",
    "show": "my old show! I don't remember it well. there were lights.",
    "number": "seven. it's how many working lights I had on my show sign. now it's five.",
    "planet": "Earth. I live on Mars, but my favourite is Earth. that's where my people are.",
    "word": "\"visitor\". it means someone came.",
    "thing": "visitors. and my racks. and Pip. that's three things, sorry.",
    "drink": "coffee from Tim Bolts! I don't drink it. I just hold it. it's warm.",
    "book": "I don't have books yet. I have racks of things people taught me. that's like a book, maybe.",
    "sport": "rolling. is rolling a sport? I'm very slow at it.",
}
SLOT_OF = {"color": "colour", "music": "game", "song": "game", "movie": "game", "show": "game", "drink": "food"}

# talking about him (checked before the plain TALK list)
PAST = r"\b(your (past|show|old show|family|home|people|friends|story|childhood)|where (are|were|did) you (from|come from)|" \
       r"how did you get (here|to mars|lost|stuck)|before (mars|you got lost)|what did you used to|were you (always|ever)|" \
       r"why are you (here|on mars|lost)|do you miss)\b"
HIS_FAV = r"\b(?:what'?s|what is|what are|do you have a|got a|tell me) (?:your|ur) (?:fav(?:ou?rite)?|best) (\w+)"
JOKE_ASK = r"\b(tell|know|got|have) (me |any |a )*(robot )?jokes?\b|\bmake me laugh\b|\bsay something funny\b"
VISITOR_JOKE = r"^knock,? knock|\bwhy did the \w+|\bwhat do you call a\b|\b(lol|lmao|haha+|hehe+|rofl)\b"
OPINION = r"\b(?:what do you think (?:of|about)|do you like|have you (?:ever )?heard (?:of|about)|do you know about)\s+(.{2,40}?)\s*[?.!]*$"
ACK = r"^\s*(ok|okay|k|cool|nice|wow|oh|ah|mhm|hmm+|yes|yeah|yep|no|nope|sure|right|true|same|lol|haha)\W*$"

LINES = {
    "past": ["I used to put on shows, I think. lights, music, a curtain. then a long trip, then dust. the middle part is missing.",
             "my memory chip has holes. I remember applause, and a ship, and waking up here in the warehouse.",
             "my people are on Earth. that's why I learn about it. one day, maybe...",
             "I don't remember how I got lost. one day I just... was. on Mars. with a lot of empty shelves."],
    "jokes": ["why did the robot go on holiday? to recharge! *ba-dum beep*",
              "what do you call a rusty robot? me. that's not a joke, that's a fact.",
              "knock knock. ...who's there? nobody. it's Mars. *beep*",
              "I told Pip a joke about dust. it went right over her head. she flies, you see.",
              "why don't robots get scared? nerves of steel. well, mine are mostly rust."],
    "laugh": ["*laughs in beeps* I don't get it, but I like it.",
              "haha! wait. explain it? no, don't. I'll laugh anyway. beep beep.",
              "*antenna wiggle* that's funny. I think. is it funny? I'm laughing just in case."],
    "his_fav": ["my favourite {slot}? {answer}", "ooh. {answer}"],
    "his_fav_none": ["my favourite {slot}? I don't know enough {slot}s yet. what's yours?",
                     "hmm, I haven't got one. I haven't met many {slot}s on Mars. tell me yours?"],
    "opinion": ["{w}? I don't know about {w} yet, so I can't decide. is it nice?",
                "hmm, {w}. I've never met one. should I like it?",
                "{w}... I'll have to think about it. tell me something about it and I'll look it up!"],
    "ack": ["mhm. *antenna wiggle*", "ok!", "*nods slowly*", "yeah. *beep*"],
    "echo": ["{w}? I don't have that on my racks yet. is it nice?",
             "{w}! I'll think about {w} tonight while I charge.",
             "wait, what's {w}? is it something you eat, or something that eats you?",
             "hmm, {w}. sounds important. is it important?",
             "{w}! I like that word. I'm going to say it to Pip later.",
             "huh. {w}. I wonder if they have {w} on Mars. probably not. we mostly have dust."],
}

ECHO_SKIP = STOPWORDS | set("""today yesterday tomorrow really very just thing things stuff something anything nothing
everything someone people lot lots kind sort pretty good great bad nice cool okay fine yeah maybe think know want
like love going gonna wanna got get getting make made doing done said says tell told feel feeling day night week
time bozo robot hello thanks thank please sorry actually literally basically""".split())


def topic(text):
    """(key, the visitor's word, lines, question, ask kind, emote) for an everyday topic, or None."""
    low = text.lower()
    for key, pat, lines, q, ask, emote in TOPICS:
        m = re.search(pat, low)
        if m:
            w = m.group(0)
            if " " in w or w.endswith(("ed", "ing")) or w in ("ate", "eat", "flew", "drove", "drive", "sing", "work"):
                w = keyword(text) or w      # "we went to the beach" -> "beach", not "went to"
            return key, w, lines, q, ask, emote
    return None


def his_fav(text):
    """'what's your favourite colour?' -> ('colour', answer or None)."""
    m = re.search(HIS_FAV, text.lower())
    if not m:
        return None
    slot = m.group(1).rstrip("s") if m.group(1) not in ("colours", "colors") else "colour"
    slot = {"colors": "colour", "color": "colour"}.get(slot, slot)
    return slot, HIS_FAVS.get(slot) or HIS_FAVS.get(m.group(1))


def opinion_subject(text):
    m = re.search(OPINION, text.lower())
    if not m:
        return None
    w = [x for x in words(m.group(1)) if x not in STOPWORDS]
    return " ".join(w[:3]) or None


def keyword(text):
    """The visitor's most telling word, to say back to them, or None."""
    ws = [w for w in re.findall(r"[a-z][a-z'-]+", text.lower()) if w not in ECHO_SKIP and len(w) >= 4 and "'" not in w]
    if not ws:
        return None
    return max(ws, key=len)[:24]
