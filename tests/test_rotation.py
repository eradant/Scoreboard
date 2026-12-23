import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)

import config
import timeutil
from rotation import Rotation
from store import Store

DEC = timeutil.parse_iso("2026-12-22T20:00")
JAN = timeutil.parse_iso("2027-01-15T20:00")
MAY = timeutil.parse_iso("2027-05-15T20:00")
JUL = timeutil.parse_iso("2027-07-15T20:00")

# Screens that draw without any download.
NO_SOURCE = ("clock", "sun_moon", "sky_event", "aurora")


class Stub:
    def __init__(self, name):
        self.NAME = name
        self.NEEDS = () if name in NO_SOURCE else (name + "_data",)


NAMES = config.EVERY_LOOP + config.TAKE_TURNS + ("aurora",)


def store(now, having=NAMES):
    s = Store({}, {name + "_data": 900 for name in NAMES})
    for name in having:
        s.put(name + "_data", {}, now)
    return s


def rotation():
    return Rotation(config, [Stub(name) for name in NAMES])


def take(r, s, now, count):
    return [r.next(s, now).NAME for _ in range(count)]


class LoopTests(unittest.TestCase):
    def test_december_loop_is_five_everyday_screens_and_three_others(self):
        r, s = rotation(), store(DEC)
        for _ in range(4):
            loop = take(r, s, DEC, 8)
            self.assertEqual(tuple(loop[:5]), config.EVERY_LOOP)
            self.assertEqual(len(set(loop)), 8)
            for name in loop[5:]:
                self.assertIn(name, config.TAKE_TURNS)

    def test_every_in_season_screen_appears_within_five_loops(self):
        r, s = rotation(), store(DEC)
        seen = set(take(r, s, DEC, 5 * 8))
        self.assertEqual(seen, set(NAMES) - {"wildfire", "aurora"})

    def test_wildfire_is_summer_only_and_snow_screens_winter_only(self):
        winter = set(take(rotation(), store(JAN), JAN, 100))
        summer = set(take(rotation(), store(JUL), JUL, 100))
        self.assertNotIn("wildfire", winter)
        self.assertIn("wildfire", summer)
        for name in config.SNOW_SCREENS:
            self.assertIn(name, winter)
            self.assertNotIn(name, summer)

    def test_smoke_is_in_every_fire_season_loop(self):
        r, s = rotation(), store(JUL)
        for _ in range(6):
            loop = take(r, s, JUL, 9)
            self.assertEqual(
                loop[:6], ["right_now", "river_outlook", "best_time",
                           "river_now", "clock", "smoke"])
            self.assertEqual(len(set(loop)), 9)

    def test_spring_swaps_the_snow_places_without_repeats(self):
        loop = take(rotation(), store(MAY), MAY, 8)
        self.assertEqual(loop[:5], ["right_now", "river_outlook", "best_time",
                                    "river_now", "clock"])
        self.assertEqual(len(set(loop)), 8)

    def test_an_expired_source_skips_its_screen(self):
        s = store(DEC)
        s.put("right_now_data", {}, DEC - config.EXPIRE_SECONDS - 1)
        self.assertNotIn("right_now", take(rotation(), s, DEC, 40))

    def test_with_no_data_only_the_screens_that_need_none(self):
        loop = take(rotation(), store(DEC, ()), DEC, 6)
        self.assertEqual(loop, ["clock", "sun_moon", "sky_event"] * 2)

    def test_screens_not_registered_are_passed_over(self):
        r = Rotation(config, [Stub("clock"), Stub("right_now"),
                              Stub("aurora")])
        self.assertEqual(take(r, store(DEC), DEC, 4),
                         ["right_now", "clock"] * 2)

    def test_unknown_time_means_aurora(self):
        self.assertEqual(rotation().next(store(DEC), None).NAME, "aurora")


class ButtonTests(unittest.TestCase):
    def test_down_enters_aurora_and_down_again_goes_back(self):
        r, s = rotation(), store(DEC)
        take(r, s, DEC, 2)
        r.press_down(DEC)
        self.assertTrue(r.aurora_on)
        self.assertEqual(take(r, s, DEC, 2), ["aurora", "aurora"])
        r.press_down(DEC)
        self.assertFalse(r.aurora_on)
        self.assertEqual(take(r, s, DEC, 2), ["snow_report", "mountains"])

    def test_up_leaves_aurora_for_the_next_screen(self):
        r, s = rotation(), store(DEC)
        take(r, s, DEC, 2)
        r.press_down(DEC)
        take(r, s, DEC, 1)
        r.press_up(DEC)
        self.assertFalse(r.aurora_on)
        self.assertEqual(take(r, s, DEC, 1), ["mountains"])

    def test_down_during_a_stand_in_aurora_does_not_latch_it(self):
        for now, having in ((None, NAMES), (DEC, ())):
            r = Rotation(config, [Stub("right_now"), Stub("aurora")])
            self.assertEqual(r.next(store(DEC, having), now).NAME, "aurora")
            r.press_down(DEC)
            self.assertFalse(r.aurora_on)
            self.assertEqual(take(r, store(DEC), DEC, 1), ["right_now"])

    def test_down_works_again_once_a_real_screen_has_shown(self):
        r = Rotation(config, [Stub("right_now"), Stub("aurora")])
        r.next(store(DEC, ()), DEC)
        take(r, store(DEC), DEC, 1)
        r.press_down(DEC)
        self.assertTrue(r.aurora_on)

    def test_no_alerts_without_alert_screens(self):
        self.assertIsNone(rotation().alert(store(DEC), DEC))


class WantedTests(unittest.TestCase):
    def test_sources_of_registered_screens_in_season(self):
        screens = [Stub("clock"), Stub("right_now"), Stub("wildfire")]
        screens[0].USES = ("extra",)
        r = Rotation(config, screens)
        self.assertEqual(r.wanted(DEC), {"extra", "right_now_data"})
        everything = {"extra", "right_now_data", "wildfire_data"}
        self.assertEqual(r.wanted(JUL), everything)
        self.assertEqual(r.wanted(None), everything)


if __name__ == "__main__":
    unittest.main()
