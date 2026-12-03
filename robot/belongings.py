"""Things he was given: each granted want becomes a real object in his world.

When the owner grants a want (robot/wants.py), the thing appears where it makes
sense (a lamp over his sorting spot, a telescope at his sky-watching spot, a
book on his desk...) and stays there. He goes to look at it when it arrives,
and he uses it whenever he does the thing it is for.

Each object has one small, plain-rules effect that fits it (numbers in
config.py under "belongings"). None of them touch fuel, progress, memories or
the rules of his world: they only make one of his own activities go a little
easier. Effects never stack beyond one of each kind (books cap at BOOKS_MAX).
"""
from . import config

# key: (where it goes, what it does for him) - shown on the brain page and in 3D
THINGS = {
    "panel_cover": ("folded beside his solar panel", "in a dust storm he pulls it over the panel, so it charges a little better"),
    "battery": ("next to his charging dock", "everything he does drains his battery a little slower"),
    "parts_box": ("on his workbench outside", "it came with a few spare parts inside"),
    "oil": ("on his workbench outside", "oiled joints wear out a little slower"),
    "company": ("at his sky-watching spot, waiting for him", "a little puppet friend: he gets lonely a little slower"),
    "dictionary": ("on a stand at his thinking spot", "pondering clears up confusion a little faster"),
    "second_bench": ("by his old terminal", "putting lessons on the racks clears his head a little faster"),
    "telescope": ("at his sky-watching spot", "looking for Earth comforts him a little more"),
    "radio": ("on his workbench outside", "he listens to it while he tinkers, so he feels less alone"),
    "book": ("on his computer desk", "reading on his computer satisfies his curiosity a little more"),
    "shelf": ("next to his old shelf", "room for more of the things people leave him"),
    "lamp": ("over his sorting spot in the warehouse", "sorting lessons at night goes a little better"),
}


def _sol(robot, t):
    from . import mars
    return mars.sols_between(robot.s.get("born_at", t), t) + 1


def give(robot, w, t, fresh=True):
    """A granted want becomes an object. Returns the new belonging or None (already has it).
    fresh=False (catching up old grants): no parts refill and no visit."""
    s = robot.s
    have = s.setdefault("belongings", [])
    key = w["key"]
    if key not in THINGS:
        return None
    if any(b.get("want_id") == w["id"] for b in have):
        return None
    if key != "book" and any(b["key"] == key for b in have):
        return None
    b = {"key": key, "text": w["text"], "want_id": w["id"], "at": t, "sol": _sol(robot, t),
         "note": (w.get("note") or "")[:140]}
    if key == "book":
        b["topic"] = w.get("topic") or w["text"].replace("a book about ", "", 1)[:40]
    have.append(b)
    old_books = [x for x in have if x["key"] == "book"][:-config.BOOKS_KEEP]
    if old_books:   # only the newest books stay on his desk; everything else he keeps for good
        have[:] = [x for x in have if not any(x is o for o in old_books)]
    if fresh:
        if key == "parts_box":
            s["parts"] = min(config.MAX_PARTS, s["parts"] + config.PARTS_BOX_PARTS)
        s["admiring"] = {"key": key, "until": t + config.ADMIRE_MIN * 60}
    return b


def catch_up(robot, t):
    """Wants granted before belongings existed still become objects (once)."""
    for w in robot.s.get("wants") or []:
        if w.get("status") == "granted":
            give(robot, w, w.get("done_at") or t, fresh=False)


def has(s, key):
    return any(b["key"] == key for b in s.get("belongings") or [])


def books(s):
    return min(config.BOOKS_MAX, sum(1 for b in s.get("belongings") or [] if b["key"] == "book"))


def adjust_fx(s, action, fx, night, storm):
    """His things make his own activities a little easier. Returns a new fx dict."""
    if not s.get("belongings"):
        return fx
    fx = dict(fx)

    def boost(need, k):
        if fx.get(need, 0) < 0:      # only strengthen something that already helps
            fx[need] *= k
    if action == "ponder" and has(s, "dictionary"):
        boost("confusion", config.DICTIONARY_PONDER)
    if action == "sort_racks":
        if has(s, "second_bench"):
            boost("confusion", config.SECOND_BENCH_SORT)
        if night and has(s, "lamp"):
            boost("confusion", config.LAMP_NIGHT_SORT)
    if action == "watch_sky" and has(s, "telescope"):
        boost("loneliness", config.TELESCOPE_SKY)
    if action == "browse" and books(s):
        boost("curiosity", 1 + config.BOOK_BROWSE * books(s))
    if action == "tinker" and has(s, "radio"):
        fx["loneliness"] = fx.get("loneliness", 0) + config.RADIO_TINKER
    if action == "recharge" and storm and has(s, "panel_cover") and fx.get("battery", 0) > 0:
        fx["battery"] *= config.PANEL_COVER_STORM
    if has(s, "battery") and fx.get("battery", 0) < 0:
        fx["battery"] *= config.BIG_BATTERY_DRAIN
    return fx


def passive(s, need, v):
    """The always-on drift of a need, after his things."""
    if need == "battery" and has(s, "battery"):
        return v * config.BIG_BATTERY_DRAIN
    if need == "loneliness" and v > 0 and has(s, "company"):
        return v * config.COMPANY_LONELY
    return v


def wear_factor(s):
    return config.OIL_WEAR if has(s, "oil") else 1.0


def hoard_max(s):
    return config.HOARD_MAX + (config.SHELF_EXTRA if has(s, "shelf") else 0)


def admiring(s, t):
    a = s.get("admiring")
    return a["key"] if a and t < a["until"] else ""


def public(s, t=None):
    out = []
    for b in s.get("belongings") or []:
        where, does = THINGS.get(b["key"], ("", ""))
        out.append({"key": b["key"], "text": b["text"], "at": b["at"], "sol": b.get("sol"), "note": b.get("note", ""),
                    "topic": b.get("topic", ""), "where": where, "does": does})
    return out
