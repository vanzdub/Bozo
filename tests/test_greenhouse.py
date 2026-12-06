"""The greenhouse as a working life-support facility (robot/greenhouse.py, added 2026-12-05). No network."""
import json, os, random, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot import config, garden, greenhouse
from tests.test_robot import T0, make

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(r, minutes, daylight=True, storm=0.0, season="spring", chunk=10, faults=False):
    """Run the machines (and the plants) for a while. With faults=False no new faults happen."""
    keep = config.GH_FAULT
    if not faults:
        config.GH_FAULT = 0.0
    try:
        t = T0
        for _ in range(minutes // chunk):
            garden.step(r, t, chunk, daylight, storm, season)
            greenhouse.step(r, t, chunk, daylight, storm, season)
            t += chunk * 60
    finally:
        config.GH_FAULT = keep
    return r.s["garden"]["plant"]


def fac(r):
    return greenhouse.ensure(r.s["garden"], T0)


class Machines(unittest.TestCase):
    def setUp(self):
        _, self.r, _ = make()
        self.r.s["action"] = "recharge"
        self.f = fac(self.r)

    def test_a_quiet_day_keeps_the_air_warm_and_breathable(self):
        run(self.r, 12 * 60, daylight=True)
        f = run(self.r, 12 * 60, daylight=False)
        self.assertTrue(18 <= f["temp"] <= 24, f["temp"])
        self.assertTrue(20 <= f["o2"] <= 22, f["o2"])
        self.assertGreater(f["co2"], 600)
        self.assertGreater(f["pressure"], 65)
        self.assertGreater(f["battery"], 20)
        self.assertEqual(f["alarms"], [])
        # the drip line kept the pots watered without him
        for p in garden.plants(self.r.s["garden"]):
            self.assertGreater(p["water"], config.GARDEN_THIRSTY)

    def test_a_broken_heater_lets_the_night_in(self):
        self.f["machines"]["heater"]["fault"] = "the heater's element burnt out"
        f = run(self.r, 10 * 60, daylight=False)
        self.assertLess(f["temp"], config.GH_COLD)
        self.assertIn("cold", f["alarms"])
        self.assertTrue(greenhouse.night_call(self.r.s, T0))
        self.assertEqual(garden.score(self.r.s, T0, False, 0.0), config.GH_NIGHT_CALL)   # he gets up for it

    def test_a_broken_drip_line_dries_the_pots_and_he_waters_by_hand(self):
        self.f["machines"]["irrigation"]["fault"] = "a drip line is blocked"
        run(self.r, 3 * 24 * 60)
        self.assertTrue(any(p["water"] < config.GARDEN_THIRSTY for p in garden.plants(self.r.s["garden"])))
        jobs = [j[0] for j in greenhouse.plan(self.f, self.r.s["garden"], T0)]
        self.assertEqual(jobs[0], "fix")
        self.assertIn("water", jobs)

    def test_a_leaking_seal_drops_the_pressure_and_a_clogged_filter_starves_the_plants(self):
        self.f["machines"]["hull"]["fault"] = "a door seal on the airlock is leaking"
        self.f["machines"]["air"]["fault"] = "the air handler's dust filter is clogged"
        f = run(self.r, 12 * 60)
        self.assertLess(f["pressure"], config.GH_PRESSURE_LOW)
        self.assertLess(f["co2"], 600)
        self.assertLess(self.r.s["garden"]["env"]["k"], 1.0)

    def test_no_sun_flattens_the_battery_then_the_fuel_cell_keeps_the_heat_on(self):
        self.f["h2"] = 100.0
        f = run(self.r, 3 * 24 * 60, daylight=False)      # three days of dark (a bad storm)
        self.assertLess(f["battery"], 8)
        self.assertFalse(f["machines"]["lights"]["on"])     # the lights were shed first
        self.assertLess(f["h2"], 100)                        # the fuel cell has been working
        self.assertGreater(f["temp"], 10)

    def test_dust_and_empty_hoppers_make_chores(self):
        self.f["dust"] = 80.0
        self.f["ice"] = 5.0
        self.f["nutrients"] = 10.0
        jobs = [j[0] for j in greenhouse.plan(self.f, self.r.s["garden"], T0)]
        for j in ("brush", "ice", "mix"):
            self.assertIn(j, jobs)
        self.assertGreater(greenhouse.pull(self.r.s, T0, True), 0.15)

    def test_machines_wear_and_break_by_rule(self):
        f = run(self.r, 40 * 24 * 60, faults=True)
        self.assertGreater(f["faults"], 0)
        self.assertTrue(all(m["wear"] > 5 for m in f["machines"].values()))


class Shift(unittest.TestCase):
    def test_his_shift_fixes_faults_first_then_does_the_chores(self):
        _, r, _ = make()
        f = fac(r)
        f["machines"]["oxygen"]["fault"] = "the water feed to the oxygen maker is blocked"
        f["machines"]["oxygen"]["fix"] = "cleared the blocked water feed to the oxygen maker"
        f["machines"]["oxygen"]["wear"] = 80.0
        f["dust"] = 70.0
        r.s["action"] = "garden"
        greenhouse.start(r, T0)
        self.assertEqual(f["job"]["task"], "fix")
        pub = greenhouse.public(r.s, T0)
        self.assertEqual(pub["job"]["place"], "oxygen")
        self.assertIn("oxygen maker", pub["job"]["words"])
        t = T0
        for _ in range(40):
            greenhouse.step(r, t, 1, True, 0.0, "spring")
            t += 60
        self.assertIsNone(f["machines"]["oxygen"]["fault"])
        self.assertLess(f["machines"]["oxygen"]["wear"], 80)
        self.assertLess(f["dust"], 10)
        self.assertEqual(f["fixed"], 1)
        texts = [e["text"] for e in r.store.q("select text from events where type='garden'")]
        self.assertTrue(any("cleared the blocked water feed" in x for x in texts))

    def test_the_engine_sends_him_and_plans_his_shift(self):
        _, r, _ = make()
        f = fac(r)
        f["machines"]["air"]["fault"] = "the air handler's dust filter is clogged"
        scores, _ = r.base_scores(T0)
        self.assertGreater(scores["garden"], 0.4)
        r.rng = random.Random(1)
        for _ in range(400):      # it is a likely pick, not a sure one: whims decide (was 50 tries, which only just passed)
            r.choose(T0)
            if r.s["action"] == "garden":
                break
        self.assertEqual(r.s["action"], "garden")
        self.assertEqual(f["job"]["machine"], "air")

    def test_public_shape_and_never_touches_fuel(self):
        _, r, _ = make()
        stocks = dict(r.s["stocks"])
        run(r, 3 * 24 * 60, faults=True)
        pub = garden.public(r.s, T0)["facility"]
        self.assertEqual([m["key"] for m in pub["machines"]], greenhouse.ORDER)
        for k in ("temp", "o2", "co2", "pressure", "battery", "water", "ice", "nutrients"):
            self.assertIn(k, pub["readings"])
        json.dumps(pub)
        self.assertEqual(r.s["stocks"], stocks)

    def test_old_saves_get_the_machines(self):
        _, r, _ = make()
        r.s["garden"].pop("plant", None)
        greenhouse.step(r, T0, 1, True, 0.0, "spring")
        self.assertIn("machines", r.s["garden"]["plant"])


class Layout(unittest.TestCase):
    def test_the_page_and_blender_share_one_layout(self):
        with open(os.path.join(HERE, "web", "gh_layout.js")) as fh:
            src = fh.read()
        self.assertTrue(src.startswith("export default {"))
        L = json.loads(src[src.index("{"):src.rindex("}") + 1])
        self.assertEqual(set(L["machines"]), set(greenhouse.ORDER))
        self.assertEqual(len(L["pots"]), config.GARDEN_POTS_MAX)
        h = L["hull"]
        # big enough to walk in: a wide aisle under a tall roof, and a door Bozo (2.6 m) fits through
        self.assertGreaterEqual(h["x1"] - h["x0"], 15)
        self.assertGreaterEqual(h["top"], 4.5)
        self.assertGreaterEqual(L["airlock"]["doorH"], 2.9)
        for b in L["beds"]:
            self.assertGreaterEqual(min(abs(b["z0"]), abs(b["z1"])), 0.9)
        for k, m in L["machines"].items():
            self.assertTrue(h["x0"] <= m["x"] <= L["airlock"]["x1"] and abs(m["z"]) < h["hw"], k)
        for task in ("fix", "water", "brush", "ice", "mix", "rounds"):
            self.assertIn(task, greenhouse.TASK_MIN)
        for place in list(greenhouse.TASK_PLACE.values()) + greenhouse.ORDER + ["drill", "panel"]:
            self.assertIn(place, L["spots"])


if __name__ == "__main__":
    unittest.main()
