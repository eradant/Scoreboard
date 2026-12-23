"""The road screen: what it says, when, and that it needs a key."""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)
sys.path.append(os.path.join(ROOT, "tools"))
sys.path.append(os.path.join(ROOT, "tests"))

import config
import gfx
import net
import timeutil
from fakes import NOW, SETTINGS, fixture_store
from rotation import Rotation
from screens import clock, road
from sources import home, roads
from test_app import UNSET, Rig
from test_screens import drawn, lit, overlaps, strings

SUMMER = timeutil.parse_iso("2026-07-14T19:00:00Z")


def report(**changes):
    values = {"temp_f": 29.2, "surface": 6, "chains": "A", "at": NOW - 3600,
              "until": NOW + 3600, "snowing": False}
    values.update(changes)
    return values


def store(shasta=None, ashland=None, **changes):
    """A store with a report for both roads, or what is given for them."""
    both = fixture_store()
    data = {"shasta": report(**changes), "ashland": report(**changes)}
    for key, value in (("shasta", shasta), ("ashland", ashland)):
        if value is not None:
            data[key] = value
    both.put("roads", data, NOW)
    return both


def shown(with_store, now=NOW):
    """The text for the road whose turn it is, without stepping."""
    return strings(drawn(road, with_store, now))


class RoadScreenTests(unittest.TestCase):
    def setUp(self):
        road._turn = None

    def test_the_saved_reply(self):
        saved = fixture_store()
        road.advance(saved, NOW)
        self.assertEqual(shown(saved), [
            "SISKIYOU SUMMIT", "34°", "BARE PAVEMENT", "CARRY CHAINS",
            "OR TRACTION TIRES"])
        road.advance(saved, NOW)
        self.assertEqual(shown(saved), [
            "MT ASHLAND ROAD", "24°", "PACKED SNOW", "CARRY CHAINS",
            "OR TRACTION TIRES"])
        road.advance(saved, NOW)
        self.assertEqual(shown(saved)[0], "SISKIYOU SUMMIT")

    def test_a_redraw_does_not_step(self):
        road.advance(store(), NOW)
        self.assertEqual(shown(store()), shown(store()))

    def test_each_surface_code(self):
        words = {1: "BARE PAVEMENT", 2: "SPOTS OF ICE", 3: "BLACK ICE",
                 4: "STANDING WATER", 5: "SNOW BREAKING UP",
                 6: "PACKED SNOW", 0: "NO REPORT", 7: "NO REPORT", None: "NO REPORT"}
        for code, said in words.items():
            self.assertEqual(shown(store(surface=code))[2], said, code)

    def test_each_chain_rule(self):
        rules = {
            "0": ["NO CHAIN RULE"],
            "A": ["CARRY CHAINS", "OR TRACTION TIRES"],
            "B": ["CHAINS IF TOWING", "REQUIRED. ALSO OVER 10,000 LB"],
            "B1": ["CHAINS IF TOWING", "REQUIRED. ALSO OVER 10,000 LB"],
            "C": ["CHAINS REQUIRED", "TRACTION TIRES OK UNDER 10,000",
                  "LB IF NOT TOWING"],
            "D": ["CHAINS REQUIRED", "TRACTION TIRES NOT ENOUGH"],
            "E": ["CHECK TRIPCHECK"],
            None: ["CHECK TRIPCHECK"],
        }
        for code, said in rules.items():
            self.assertEqual(shown(store(chains=code))[3:], said, code)

    def test_chain_rules_are_colored_by_severity(self):
        def color(code):
            s = drawn(road, store(chains=code, surface=0))
            return {c for (x, y), c in lit(s).items() if 23 <= y < 30}

        for code, rgb in (("0", gfx.GREEN), ("A", gfx.HOT), ("B", road.RED),
                          ("C", road.RED), ("D", road.RED), ("E", gfx.SUN)):
            self.assertEqual(color(code), {gfx.snap(rgb)}, code)

    def test_a_report_past_its_time_or_12_hours_old_is_not_current(self):
        at = timeutil.parse_iso("2026-12-22T23:25:00Z")  # 3:25 PM Pacific
        for changes in (dict(at=at, until=NOW - 1),
                        dict(at=NOW - 12 * 3600 - 1, until=NOW + 3600),
                        dict(at=NOW - 12 * 3600 - 1, until=None)):
            old = store(snowing=True, **changes)
            texts = shown(old)
            self.assertEqual(texts[:2], ["SISKIYOU SUMMIT", "OLD REPORT"])
            self.assertEqual(len(texts), 3, texts)
            s = drawn(road, old)  # no temperature, and no snow falls
            first = lit(s)
            road.tick(s, old, NOW, 1.0)
            self.assertFalse([at for at, c in lit(s).items()
                              if c == gfx.WHITE and first.get(at) != c])
        self.assertEqual(shown(store(at=at, until=NOW - 1))[2],
                         "DEC 22 3 PM")

    def test_a_report_just_inside_both_limits_is_current(self):
        for changes in (dict(at=NOW - 12 * 3600, until=NOW),
                        dict(until=None)):
            self.assertIn("PACKED SNOW", shown(store(**changes)), changes)

    def test_a_report_from_the_future_is_not_current(self):
        self.assertIn("PACKED SNOW", shown(store(at=NOW + 300, until=None)))
        self.assertIn("OLD REPORT", shown(store(at=NOW + 301, until=None)))

    def test_both_roads_old(self):
        old = store(until=NOW - 1)
        for title in ("SISKIYOU SUMMIT", "MT ASHLAND ROAD"):
            road.advance(old, NOW)
            self.assertEqual(shown(old)[:2], [title, "OLD REPORT"])

    def test_a_missing_road_says_so(self):
        only = fixture_store()
        only.put("roads", {"ashland": report()}, NOW)
        road.advance(only, NOW)
        self.assertEqual(shown(only), [
            "SISKIYOU SUMMIT", "NO REPORT", "CHECK TRIPCHECK"])
        road.advance(only, NOW)
        self.assertIn("PACKED SNOW", shown(only))

    def test_no_temperature(self):
        self.assertEqual(shown(store(temp_f=None))[1], "--°")

    def test_all_text_is_on_black_above_the_picture_and_apart(self):
        cases = [dict(temp_f=-40, surface=4, chains=code)
                 for code in ("0", "A", "B", "B1", "C", "D", "E")]
        cases += [dict(temp_f=120, chains="C", snowing=True),
                  dict(until=NOW - 1),
                  dict(at=timeutil.parse_iso("2026-09-30T19:00:00Z"))]
        ground = gfx.snap(road.GROUND)
        for case in cases:
            for key in ("shasta", "ashland"):
                road.advance(store(**case), NOW)
                s = drawn(road, store(**case))
                boxes = list(s.boxes.values())
                top = min(y for (x, y), c in lit(s).items() if c == ground
                          and x == 0)
                for i, a in enumerate(boxes):
                    self.assertGreaterEqual(a[1], 0, a)
                    self.assertGreaterEqual(a[2], 0, a)
                    self.assertLessEqual(a[3], 128, a)
                    self.assertLess(a[4], top, a)
                    for b in boxes[i + 1:]:
                        self.assertFalse(overlaps(a, b), (a, b))

    def test_the_ground_is_dim_and_the_road_edges_are_bright(self):
        s = drawn(road, store())
        ground = s.palette[s.bitmap[0, 63]]
        self.assertTrue(all(ground >> n & 255 <= 0x49 for n in (16, 8, 0)))
        self.assertIn(gfx.WHITE, [s.palette[s.bitmap[x, 63]]
                                  for x in range(20, 40)])

    def test_snow_falls_only_when_it_is_snowing_and_never_over_words(self):
        def moved(snowing):
            """Pixels white in some frame and not in the first."""
            with_store = store(snowing=snowing, chains="C")
            s = drawn(road, with_store)
            boxes = list(s.boxes.values())
            words = {(x, y): lit(s).get((x, y)) for b in boxes
                     for x in range(b[1] - 1, b[3] + 1)
                     for y in range(b[2] - 1, b[4] + 1)}
            first, white = lit(s), set()
            for i in range(1, 60):
                road.tick(s, with_store, NOW, i * 0.1)
                frame = lit(s)
                self.assertEqual({at: frame.get(at) for at in words}, words)
                white |= {at for at, c in frame.items()
                          if c == gfx.WHITE and first.get(at) != c}
            return white

        self.assertEqual(moved(False), set())
        self.assertGreater(len(moved(True)), 50)

    def test_the_center_line_moves_and_little_else(self):
        s = drawn(road, store())
        first = lit(s)
        road.tick(s, store(), NOW, 0.4)
        changed = {at for at in set(first) | set(lit(s))
                   if first.get(at) != lit(s).get(at)}
        self.assertTrue(0 < len(changed) < 80, len(changed))
        self.assertTrue(all(56 <= x < 80 and y >= 34 for x, y in changed))


class KeyTests(unittest.TestCase):
    def rig(self, settings, epoch=UNSET):
        rig = Rig(epoch, settings, screens=(clock, road), sources=(home, roads))
        rig.network.data = fixture_store()
        return rig

    def test_without_a_key_never_fetched_or_shown(self):
        rig = self.rig({})
        self.assertFalse(net.usable(roads, {}))
        rig.device.set_epoch(NOW)
        rig.start()
        names = set()
        for _ in range(8):
            rig.run(10)
            names.add(rig.screen)
        self.assertNotIn("roads", rig.network.fetched())
        self.assertEqual(names, {"clock"})

    def test_with_a_key_fetched_and_shown_in_the_snow_months(self):
        rig = self.rig(SETTINGS, NOW)
        rig.start()
        names = set()
        for _ in range(4):
            names.add(rig.screen)
            rig.run(10)
        self.assertIn("roads", rig.network.fetched())
        self.assertIn("road", names)

    def test_neither_fetched_nor_shown_out_of_season(self):
        rotation = Rotation(config, (clock, road))
        self.assertNotIn("roads", rotation.wanted(SUMMER))
        self.assertIn("roads", rotation.wanted(NOW))
        self.assertNotIn("road", rotation.in_season(SUMMER))


if __name__ == "__main__":
    unittest.main()
