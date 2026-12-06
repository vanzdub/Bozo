"""Mail by rocket: letters and parcels from "somewhere far away" (added 2026-12-06 at the owner's request).

Every MAIL_GAP_DAYS (a random number of days in that range) a little mail rocket
lands by his base in the daytime (not in a storm). What's in it comes from fixed
lists: a letter, a postcard with a picture (drawn by code on the page), or a parcel.
The sender is never named and never his people: the stamp only shows a star. Nobody
can send him mail and it doesn't answer his diary (that waits for the owner's story).

A parcel can hold a keepsake for his shelf, a seed for his greenhouse, a tin of oil
(a little battery) or, rarely, a spare part. No fuel, no memories, no progress.
"""
from . import collection, config, life_clock

LETTERS = ["Dear robot, hello from somewhere far away. Keep going. From, a friend.",
           "Hello! We saw your little light. Don't forget to rest. Love, nobody you know yet.",
           "To whoever is on Mars: we hope you're having a nice day. We are. P.S. say hi to the rocks.",
           "Dear Bozo (is that your name? it says so on the envelope), we think you're doing great.",
           "Roses are red, Mars is red too. This letter is short, but it's just for you.",
           "Hello from very far away. It's raining here. Do you know what rain is? Ask someone!"]
POSTCARDS = [("a postcard of a sunny beach", "beach"), ("a postcard of a big city at night", "city"),
             ("a postcard of mountains with snow on top", "mountains"), ("a postcard of a field of flowers", "flowers"),
             ("a postcard of a sailing boat", "boat"), ("a postcard of a hot air balloon", "balloon")]
PARCELS = [("one sock (just one)", "keepsake"), ("a little snow globe with no snow in it", "keepsake"),
           ("a sticker of a smiling sun", "keepsake"), ("a tiny paper flag", "keepsake"),
           ("a seed packet: radish", "seed"), ("a tin of warm oil", "oil"), ("a spare part, wrapped in a sock", "part"),
           ("a kazoo", "keepsake"), ("a marble with a swirl inside", "keepsake")]
STAMPS = ["a stamp with a star on it", "a stamp with two stars", "a stamp with a little rocket", "a smudged stamp"]


def st(s, t):
    m = s.get("mail")
    if not m:
        m = s["mail"] = {"next_at": (life_clock.since(s) or t) + config.MAIL_FIRST_DAY * 86400, "box": [], "n": 0}
    return m


def step(robot, t, daylight, storm):
    s = robot.s
    m = st(s, t)
    if t < m["next_at"] or not daylight or storm > 0.3:
        return None
    rng = robot.rng
    m["n"] += 1
    m["next_at"] = t + rng.uniform(*config.MAIL_GAP_DAYS) * 86400
    roll = rng.random()
    item = {"n": m["n"], "at": t, "stamp": rng.choice(STAMPS)}
    if roll < 0.35:
        item.update(kind="letter", text=rng.choice(LETTERS), title="a letter")
    elif roll < 0.6:
        title, pic = rng.choice(POSTCARDS)
        item.update(kind="postcard", title=title, pic=pic, text="it just says \"wish you were here\" on the back.")
    else:
        what, kind = rng.choice(PARCELS)
        if kind == "part" and s.get("parts", 0) >= config.MAX_PARTS:
            what, kind = "a tin of warm oil", "oil"
        item.update(kind="parcel", title="a parcel", text="inside: " + what + ".")
        if kind == "keepsake":
            collection.add(robot, t, "keepsake", what, "mail", shine=rng.uniform(0.5, 1.0))
        elif kind == "seed":
            g = s.get("garden") or {}
            if g.get("seeds") is not None:
                g["seeds"]["radish"] = min(config.GARDEN_SEEDS_MAX, g["seeds"].get("radish", 0) + 2)
        elif kind == "oil":
            s["battery"] = min(100.0, s["battery"] + 10)
        elif kind == "part":
            s["parts"] = s.get("parts", 0) + 1
    m["box"].append(item)
    del m["box"][:-config.MAIL_KEEP]
    m["landed_at"] = t
    s["loneliness"] = max(0.0, s["loneliness"] - 10)
    robot.store.event(t, "mail", "a little mail rocket landed! %s, with %s. %s" % (item["title"], item["stamp"], item["text"]))
    if not robot.catching_up:
        s["thought"] = "mail! a rocket brought me %s! from somewhere far away." % item["title"]
    return item


def public(s, t):
    m = st(s, t)
    return {"box": list(reversed(m["box"]))[:10], "rocket": t - m.get("landed_at", 0) < 3 * 3600}
