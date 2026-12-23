"""The seven snow screens, and the next 24 hours."""

import importlib
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)
sys.path.append(os.path.join(ROOT, "tools"))
sys.path.append(os.path.join(ROOT, "tests"))

import config
import gfx
import timeutil
from fakes import NOW, fixture_store
from test_screens import drawn, lit, overlaps, strings

NAMES = ("snow_report", "mountains", "five_day", "next_24",
         "ride_saturday", "freezing_level", "snowpack")
KEYS = config.MOUNTAIN_KEYS
(snow_report, mountains, five_day, next_24, ride_saturday, freezing_level,
 snowpack) = [importlib.import_module("screens." + name) for name in NAMES]


def colors(s, left, top, right, bottom):
    return {color for (x, y), color in lit(s).items()
            if left <= x < right and top <= y < bottom}


def turn(screen, store):
    """What the screen shows when its next turn comes."""
    screen.advance(store, NOW)
    return strings(drawn(screen, store))


def fresh(screen):
    screen._turns.key = None
    return screen


class SnowReportTests(unittest.TestCase):
    def test_fixture_readings(self):
        store = fixture_store()
        fresh(snow_report)
        self.assertEqual(turn(snow_report, store),
                         ["MT ASHLAND", '0"', "LAST 24H", '+9" 5 DAYS',
                          '12" DEEP'])
        self.assertEqual(turn(snow_report, store),
                         ["MT SHASTA", '0"', "LAST 24H", '+17" 5 DAYS',
                          '27" DEEP'])

    def test_a_redraw_does_not_step(self):
        store = fixture_store()
        fresh(snow_report)
        first = turn(snow_report, store)
        self.assertEqual(strings(drawn(snow_report, store)), first)
        self.assertEqual(strings(drawn(snow_report, store)), first)

    def test_skips_a_mountain_with_no_forecast(self):
        store = fixture_store()
        del store.get("mountains")["shasta"]
        fresh(snow_report)
        names = [turn(snow_report, store)[0] for _ in range(4)]
        self.assertEqual(names, ["MT ASHLAND", "MT BACHELOR",
                                 "HOOD MEADOWS", "MT ASHLAND"])

    def test_missing_readings_are_dashes_not_zero(self):
        store = fixture_store()
        store.put("recent_snow", {}, NOW)
        store.put("mountains", {"ashland": [(2026, 12, 22, 0, 1, 0, 3)]}, NOW)
        store.put("snotel", store.get("snotel"), NOW - 13 * 3600)
        fresh(snow_report)
        self.assertEqual(turn(snow_report, store),
                         ["MT ASHLAND", "--", "LAST 24H", "+-- 5 DAYS"])

    def test_no_depth_from_an_old_reading(self):
        store = fixture_store()
        store.get("snotel")["ashland"]["date"] = (2026, 12, 19)
        fresh(snow_report)
        self.assertNotIn('12" DEEP', turn(snow_report, store))

    def test_snow_falls_behind_the_picture(self):
        store = fixture_store()
        fresh(snow_report)
        s = drawn(snow_report, store)
        still = {at: color for at, color in lit(s).items()
                 if color not in (0x6D92DB, gfx.WHITE)}
        for i in range(100):
            snow_report.tick(s, store, NOW, i * 0.1)
            now_lit = lit(s)
            self.assertEqual({at: now_lit.get(at) for at in still}, still)


class MountainComparisonTests(unittest.TestCase):
    def test_sorted_by_the_last_day_with_ties_in_config_order(self):
        self.assertEqual(
            strings(drawn(mountains, fixture_store())),
            ["LAST 24H", "5 DAY",
             "BACHELOR", '4"', "+11", "MEADOWS", '4"', "+23",
             "ASHLAND", '0"', "+9", "SHASTA", '0"', "+17"])

    def test_missing_snow_goes_last_as_dashes(self):
        store = fixture_store()
        del store.get("recent_snow")["bachelor"]
        del store.get("mountains")["bachelor"]
        texts = strings(drawn(mountains, store))
        self.assertEqual(texts[-3:], ["BACHELOR", "--", "+--"])

    def test_the_leader_is_picked_out_only_if_it_snowed(self):
        s = drawn(mountains, fixture_store())
        self.assertIn(gfx.SUN, colors(s, 0, 10, 56, 17))
        store = fixture_store()
        store.put("recent_snow", dict.fromkeys(KEYS, 0), NOW)
        self.assertNotIn(gfx.SUN, colors(drawn(mountains, store), 0, 0,
                                         128, 64))


class FiveDayTests(unittest.TestCase):
    def test_the_five_days_after_today(self):
        fresh(five_day)
        texts = turn(five_day, fixture_store())
        self.assertEqual(texts[0], "MT ASHLAND")
        self.assertEqual(texts[1:5], ["WED", "28", "16", "THU"])
        self.assertEqual([t for t in texts if t.endswith('"')], ['5"', '3"'])
        self.assertEqual([t for t in texts if t.isalpha()],
                         ["WED", "THU", "FRI", "SAT", "SUN"])

    def test_steps_on_each_turn_but_not_on_a_redraw(self):
        store = fixture_store()
        fresh(five_day)
        turn(five_day, store)
        self.assertEqual(turn(five_day, store)[0], "MT SHASTA")
        self.assertEqual(strings(drawn(five_day, store))[0], "MT SHASTA")

    def thursday(self, code, high, inches):
        """The colors of Thursday's picture for that forecast."""
        store = fixture_store()
        store.get("mountains")["ashland"][4] = (
            2026, 12, 24, inches, high, 15, code)
        fresh(five_day)
        five_day.advance(store, NOW)
        return colors(drawn(five_day, store), 27, 15, 51, 33)

    def test_rain_at_or_below_freezing_is_not_drawn_as_rain(self):
        rain = {0xB6B6DB, gfx.BLUE}
        snowing = {0xB6B6DB, gfx.ICE}
        plain = {gfx.WHITE}
        snap = lambda wanted: {gfx.snap(rgb) for rgb in wanted}
        for code, high, inches, picture in (
                (51, 26, 0, plain), (61, 32, 0.09, plain),
                (51, 26, 0.1, snowing), (81, 32, 3, snowing),
                (51, 33, 0, rain), (61, 33, 3, rain)):
            self.assertEqual(self.thursday(code, high, inches),
                             snap(picture), (code, high, inches))
        for code in (56, 57, 66, 67):
            self.assertEqual(self.thursday(code, 26, 0.5), snap(rain), code)

    def test_a_missing_day_is_dashes_in_its_own_column(self):
        store = fixture_store()
        del store.get("mountains")["ashland"][4]  # Thursday the 24th
        fresh(five_day)
        texts = turn(five_day, store)
        self.assertEqual(texts[4:10], ["THU", "--", "--", "FRI", "26", "15"])


class Next24Tests(unittest.TestCase):
    def store(self, temps, snow=0, arrived=NOW):
        store = fixture_store()
        start = NOW - NOW % 3600
        store.get("home")["hours"] = [
            (start + i * 3600, temp, snow, 0, 0, 0)
            for i, temp in enumerate(temps)]
        store.put("home", store.get("home"), arrived)
        return store

    def test_title_high_low_and_times(self):
        self.assertEqual(
            strings(drawn(next_24, fixture_store())),
            ["NEXT 24H", "HI 49°", "LO 34°", "NOW", "11P", "5A", "11A"])

    def test_snow_is_drawn_as_bars(self):
        def bars(amount):
            s = drawn(next_24, self.store([30] * 24, amount))
            return len([at for at, color in lit(s).items()
                        if color == gfx.ICE and 45 <= at[1] < 55])

        self.assertEqual(bars(0), 0)
        self.assertEqual(bars(0.01), 24 * 4)
        self.assertGreater(bars(1), bars(0.1))

    def test_hours_already_past_are_left_out(self):
        store = self.store([90] * 5 + [30] * 19, arrived=NOW - 5 * 3600)
        for i, row in enumerate(store.get("home")["hours"]):
            store.get("home")["hours"][i] = (row[0] - 5 * 3600,) + row[1:]
        texts = strings(drawn(next_24, store))
        self.assertIn("HI 30°", texts)

    def test_no_hours_at_all(self):
        self.assertEqual(strings(drawn(next_24, self.store([]))),
                         ["NEXT 24H", "HI --", "LO --"])

    def test_a_dot_runs_along_the_curve(self):
        store = fixture_store()
        s = drawn(next_24, store)
        next_24.tick(s, store, NOW, 1.0)
        first = lit(s)
        next_24.tick(s, store, NOW, 2.0)
        changed = set(first.items()) ^ set(lit(s).items())
        self.assertTrue(0 < len(changed) <= 4, changed)


class RideSaturdayTests(unittest.TestCase):
    def test_fixture_ranking(self):
        self.assertEqual(
            strings(drawn(ride_saturday, fixture_store())),
            ["RIDE SATURDAY", "SHASTA", '10"', "1H45", "MEADOWS", '16"',
             "5H", "ASHLAND", '5"', "1H", "BACHELOR", '9"', "3H30"])

    def test_the_pick_is_banded(self):
        s = drawn(ride_saturday, fixture_store())
        self.assertIn(ride_saturday._BAND, colors(s, 0, 12, 128, 23))
        self.assertNotIn(ride_saturday._BAND, colors(s, 0, 23, 128, 64))

    def test_the_band_is_too_dim_to_wash_out_white(self):
        band = ride_saturday._BAND
        for channel in (band >> 16, band >> 8 & 255, band & 255):
            self.assertLessEqual(channel, 0x24)

    def test_no_pick_and_dashes_without_a_forecast(self):
        store = fixture_store()
        store.put("mountains", {}, NOW)
        s = drawn(ride_saturday, store)
        self.assertEqual(strings(s).count("--"), 4)
        self.assertNotIn(ride_saturday._BAND, lit(s).values())


class FreezingLevelTests(unittest.TestCase):
    def store(self, feet):
        store = fixture_store()
        store.put("freezing",
                  {key: [(NOW + 3600, feet)] for key in KEYS}, NOW)
        return store

    def test_warmest_point_of_the_next_two_days(self):
        self.assertEqual(
            strings(drawn(freezing_level, fixture_store())),
            ["FREEZING LEVEL", "NEXT 48H", "5.3K", "ASHL", "5.4K", "SHAS",
             "5.7K", "BACH", "4.9K", "HOOD"])

    def test_points_past_or_beyond_two_days_are_not_used(self):
        store = self.store(1000)
        for key in KEYS:
            store.get("freezing")[key] += [(NOW - 60, 9000),
                                           (NOW + 49 * 3600, 9000)]
        self.assertEqual(strings(drawn(freezing_level, store)).count("1.0K"),
                         4)

    def test_snow_mixed_and_rain_against_base_and_top(self):
        def mountain(feet):  # Meadows: 4528 to 7305
            s = drawn(freezing_level, self.store(feet))
            return colors(s, 99, 9, 128, 45) - {0xFF4992}

        self.assertEqual(mountain(4528), {gfx.WHITE})
        self.assertEqual(mountain(4600), {gfx.WHITE, gfx.HOT})
        self.assertEqual(mountain(7200), {gfx.WHITE, gfx.HOT})
        self.assertEqual(mountain(7305), {gfx.HOT})

    def test_a_mountain_with_no_levels_shows_dashes(self):
        store = fixture_store()
        del store.get("freezing")["shasta"]
        texts = strings(drawn(freezing_level, store))
        self.assertEqual(texts[4:6], ["--", "SHAS"])
        self.assertIn("HOOD", texts)


class SnowpackTests(unittest.TestCase):
    def test_percent_of_median(self):
        self.assertEqual(
            strings(drawn(snowpack, fixture_store())),
            ["SNOWPACK", "VS NORMAL", "ASHLAND", "41%", "BACHELOR", "51%",
             "MT HOOD", "76%"])

    def test_no_percent_without_a_median_or_a_current_date(self):
        store = fixture_store()
        data = store.get("snotel")
        data["ashland"]["median"] = 0
        data["bachelor"]["median"] = None
        data["meadows"]["swe_date"] = (2026, 12, 19)  # the depth is current
        self.assertEqual(strings(drawn(snowpack, store)).count("--"), 3)

    def test_a_missing_depth_does_not_hide_the_percent(self):
        store = fixture_store()
        store.get("snotel")["meadows"].update(depth=None, date=None)
        self.assertIn("76%", strings(drawn(snowpack, store)))


def extreme_store(inches, temp, depth, feet, percent):
    store = fixture_store()
    store.put("mountains", {
        key: [(2026, 12, day, inches, temp, temp, 75)
              for day in range(20, 30)] for key in KEYS}, NOW)
    store.put("recent_snow", dict.fromkeys(KEYS, inches), NOW)
    store.put("freezing", {
        key: [(NOW + 3600, feet),
              (timeutil.parse_iso("2026-12-26T20:00"), feet)]
        for key in KEYS}, NOW)
    station = {"depth": depth, "swe": percent, "median": 100,
               "date": (2026, 12, 22), "swe_date": (2026, 12, 22)}
    store.put("snotel", {key: dict(station) for key in KEYS
                         if key != "shasta"}, NOW)
    store.put("shasta", {"depth": depth, "date": (2026, 12, 22)}, NOW)
    start = NOW - NOW % 3600
    store.get("home")["hours"] = [
        (start + i * 3600, temp, inches, 0, 0, 0) for i in range(24)]
    return store


class ExtremeTests(unittest.TestCase):
    def test_text_stays_on_the_panel_and_apart(self):
        cases = ((99, 115, 300, 20000, 999), (99, -20, 300, 0, 999),
                 (9, 100, 0, 9999, 100), (0, -8, 100, 5000, 0))
        for name, screen in zip(NAMES, (
                snow_report, mountains, five_day, next_24, ride_saturday,
                freezing_level, snowpack)):
            for case in cases:
                store = extreme_store(*case)
                key = None
                for _ in KEYS:  # every mountain's turn
                    if hasattr(screen, "advance"):
                        screen.advance(store, NOW)
                    with self.subTest(name, case=case):
                        boxes = list(drawn(screen, store).boxes.values())
                        for i, a in enumerate(boxes):
                            self.assertGreaterEqual(a[1], 0, a)
                            self.assertGreaterEqual(a[2], 0, a)
                            self.assertLessEqual(a[3], 128, a)
                            self.assertLessEqual(a[4], 64, a)
                            for b in boxes[i + 1:]:
                                self.assertFalse(overlaps(a, b), (a, b))


    def test_comparison_bars_stay_clear_of_their_figures(self):
        for case in ((99, 30, 0, 0, 0), (9999, 30, 0, 0, 0)):
            store = extreme_store(*case)
            store.put("recent_snow", {"ashland": case[0], "shasta": 1,
                                      "bachelor": case[0] / 2,
                                      "meadows": 0}, NOW)
            s = drawn(mountains, store)
            figures = {box[2]: box for box in s.boxes.values()
                       if box[0].endswith('"')}
            totals = {box[2] - 1: box for box in s.boxes.values()
                      if box[0].startswith("+")}
            self.assertEqual((len(figures), len(totals)), (4, 4))
            for top, figure in figures.items():
                bar = [x for x in range(56, 128)
                       if s.palette[s.bitmap[x, top + 3]]
                       in (gfx.snap(gfx.ICE), gfx.snap(gfx.BLUE))
                       and x < figure[3]]  # the five-day figure is blue too
                if bar:
                    self.assertLess(max(bar) + 1, figure[1], (case, figure))
                # A blank column at least before the five-day figure.
                self.assertLess(figure[3], totals[top][1], (case, figure))

    def test_freezing_lines_stay_clear_of_the_header_and_names(self):
        for feet in (0, 2500, 5000, 9999, 20000):
            s = drawn(freezing_level, extreme_store(0, 30, 0, feet, 0))
            pink = gfx.snap(0xFF4992)

            def dashed(x, y):
                return all((s.palette[s.bitmap[x + k, y]] == pink) == (k % 2 == 0)
                           for k in range(27))

            for i in range(4):
                rows = [y for y in range(64) if dashed(3 + i * 32, y)]
                self.assertEqual(len(rows), 1, (feet, i))
                # The header ends on row 5 and the names start on row 59.
                self.assertTrue(7 <= rows[0] <= 57, (feet, rows))


class SettingsTests(unittest.TestCase):
    def test_only_two_screens_move(self):
        for name in NAMES:
            screen = importlib.import_module("screens." + name)
            self.assertEqual(getattr(screen, "STILL", False),
                             name not in ("snow_report", "next_24"), name)

    def test_needs_and_uses(self):
        self.assertEqual(snow_report.NEEDS, ("mountains",))
        self.assertEqual(snow_report.USES,
                         ("recent_snow", "snotel", "shasta"))
        self.assertEqual(mountains.USES, ("recent_snow",))
        self.assertEqual(ride_saturday.USES, ("freezing",))
        self.assertEqual(next_24.NEEDS, ("home",))


if __name__ == "__main__":
    unittest.main()
