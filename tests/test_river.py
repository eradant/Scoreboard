"""The three river screens, what they share and the table of normal flows."""

import importlib
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)
sys.path.append(os.path.join(ROOT, "tools"))
sys.path.append(os.path.join(ROOT, "tests"))

import config
import gfx
import make_tables
import rivers
import tables
import timeutil
from fakes import NOW, fixture_store
from screens import down_the_rogue, river_now, river_outlook
from test_screens import drawn, lit, overlaps, strings

PEAK = timeutil.parse_iso("2026-12-25T18:00Z")  # Friday, 10 AM Pacific
HOUR = 3600


def river_store(gauges=None, **values):
    """The fixtures, with values set on the given gauges (by default all)."""
    store = fixture_store()
    for gauge in gauges or config.GAUGES:
        store.get("river")[gauge].update(values)
    return store


def forecast(*points):
    """[(hours from NOW, cfs)] in the shape of the forecast source."""
    return [(NOW + hours * HOUR, 1.0, cfs) for hours, cfs in points]


def assert_readable(test, s):
    """Every piece of text is on the panel and clear of the others."""
    boxes = list(s.boxes.values())
    for i, box in enumerate(boxes):
        test.assertTrue(box[1] >= 0 and box[3] <= 128 and box[4] <= 64, box)
        for other in boxes[i + 1:]:
            test.assertFalse(overlaps(box, other), (box, other))


class TableTests(unittest.TestCase):
    def test_a_median_for_every_day_of_a_leap_year(self):
        self.assertEqual(len(tables.MEDIAN_CFS), 366)
        for flow in tables.MEDIAN_CFS:
            self.assertIsInstance(flow, int)
            self.assertGreater(flow, 0)

    def test_the_file_is_what_the_generator_writes(self):
        with open(os.path.join(ROOT, "tables.py")) as f:
            self.assertEqual(f.read(), make_tables.render())

    def test_percent_of_normal(self):
        self.assertEqual(river_now.median_cfs(12, 22), 2670)
        self.assertEqual(river_now.percent_of_normal(1370, 12, 22), 51)
        self.assertEqual(river_now.median_cfs(1, 1), tables.MEDIAN_CFS[0])
        self.assertEqual(river_now.median_cfs(2, 29), tables.MEDIAN_CFS[59])
        self.assertEqual(river_now.median_cfs(3, 1), tables.MEDIAN_CFS[60])
        self.assertEqual(river_now.median_cfs(12, 31), tables.MEDIAN_CFS[365])


class SharedTests(unittest.TestCase):
    def test_thousands_separators(self):
        for number, text in ((None, "--"), (0, "0"), (999, "999"),
                             (1370, "1,370"), (100000, "100,000"),
                             (1234567, "1,234,567"), (-1500, "-1,500")):
            self.assertEqual(rivers.commas(number), text)

    def test_a_gauge_is_missing_when_old_or_without_a_time(self):
        def cfs(**values):
            store = river_store(**values)
            return rivers.reading(store, config.GRANTS_PASS, NOW)["cfs"]

        self.assertEqual(cfs(at=NOW - 12 * HOUR), 1370)
        self.assertIsNone(cfs(at=NOW - 12 * HOUR - 1))
        self.assertIsNone(cfs(at=None))
        store = fixture_store(NOW - 13 * HOUR)
        self.assertIsNone(
            rivers.reading(store, config.GRANTS_PASS, NOW)["cfs"])

    def test_a_gauge_with_a_time_in_the_future_is_missing(self):
        for ahead, cfs in ((300, 1500), (301, None)):
            store = river_store(cfs=1500, at=NOW + ahead)
            self.assertEqual(
                rivers.reading(store, config.GRANTS_PASS, NOW)["cfs"], cfs)

    def test_past_days_are_matched_by_date(self):
        store = fixture_store()
        self.assertEqual(
            rivers.past_days(store, NOW, 7),
            [(7, 1150), (6, 1160), (5, 1160), (4, 1150), (3, 1160),
             (2, 1200), (1, 1330)])
        del store.get("river_week")[2]  # Dec 17
        self.assertEqual([ago for ago, _ in rivers.past_days(store, NOW, 7)],
                         [7, 6, 4, 3, 2, 1])
        # A week on, only dates still within the last seven days remain.
        later = NOW + 5 * 24 * HOUR
        store.put("river_week", store.get("river_week"), later)
        self.assertEqual(rivers.past_days(store, later, 7),
                         [(7, 1200), (6, 1330)])
        self.assertEqual(rivers.past_days(fixture_store(NOW - 13 * HOUR),
                                          NOW, 7), [])


class RiverNowTests(unittest.TestCase):
    def test_readings(self):
        self.assertEqual(
            strings(drawn(river_now, fixture_store())),
            ["ROGUE AT GRANTS PASS", "1,370", "CFS", "1.3 FT", "45°F",
             "51% OF NORMAL", "PAST 7 DAYS"])

    def test_a_missing_main_gauge_shows_dashes_and_the_past_week(self):
        for values in (dict(cfs=None, ft=None, temp_f=None),
                       dict(at=NOW - 13 * HOUR)):
            s = drawn(river_now,
                      river_store((config.GRANTS_PASS,), **values))
            self.assertEqual(
                strings(s),
                ["ROGUE AT GRANTS PASS", "--", "CFS", "-- FT", "--°F",
                 "--% OF NORMAL", "PAST 7 DAYS"])
            self.assertTrue([at for at in lit(s) if at[1] >= 52])

    def test_no_water_without_a_past_week(self):
        store = fixture_store()
        store.put("river_week", [], NOW)
        s = drawn(river_now, store)
        self.assertNotIn("PAST 7 DAYS", strings(s))
        self.assertFalse([at for at in lit(s) if at[1] >= 40])

    def test_extremes_fit(self):
        for cfs, ft, temp_f in ((1, -0.4, 31.0), (100000, 38.5, 100.0),
                                (58000, 20.25, 45.0)):
            with self.subTest(cfs):
                s = drawn(river_now,
                          river_store(cfs=cfs, ft=ft, temp_f=temp_f))
                assert_readable(self, s)
        self.assertIn("999+% OF NORMAL",
                      strings(drawn(river_now, river_store(cfs=100000))))
        self.assertIn("0% OF NORMAL",
                      strings(drawn(river_now, river_store(cfs=1))))

    def test_only_a_few_pixels_of_the_water_move(self):
        store = fixture_store()
        s = drawn(river_now, store)
        first = lit(s)
        river_now.tick(s, store, NOW, 0.12)  # the flecks have moved by one
        second = lit(s)
        changed = [at for at in set(first) | set(second)
                   if first.get(at) != second.get(at)]
        self.assertTrue(changed)
        self.assertLess(len(changed), 80)
        self.assertTrue(all(y >= 42 for _, y in changed))
        self.assertFalse(getattr(river_now, "STILL", False))

    def test_the_stale_marker_survives_the_moving_water(self):
        store = fixture_store()
        s = drawn(river_now, store)
        s.rect(126, 62, 2, 2, gfx.SUN)
        for i in range(60):
            river_now.tick(s, store, NOW, i * 0.12)
            for at in ((126, 62), (127, 62), (126, 63), (127, 63)):
                self.assertEqual(lit(s).get(at), gfx.snap(gfx.SUN), i)


class HeadlineTests(unittest.TestCase):
    def word(self, points, current=1000):
        return river_outlook.headline(forecast(*points), current, NOW)

    def test_the_fixture_is_rising_to_friday_morning(self):
        store = fixture_store()
        self.assertEqual(
            river_outlook.headline(store.get("river_forecast"), 1370, NOW),
            ("RISING", 3150, PEAK))

    def test_thresholds(self):
        self.assertEqual(self.word([(1, 1199), (2, 801)]),
                         ("STEADY", 1000, None))
        self.assertEqual(self.word([(1, 1200)]),
                         ("RISING", 1200, NOW + HOUR))
        self.assertEqual(self.word([(5, 900), (9, 800)]),
                         ("FALLING", 800, NOW + 9 * HOUR))

    def test_a_coming_rise_outranks_a_fall(self):
        self.assertEqual(self.word([(1, 500), (9, 2000)])[0], "RISING")

    def test_only_the_next_72_hours_count(self):
        self.assertEqual(self.word([(72, 3000)])[0], "RISING")
        self.assertIsNone(self.word([(73, 3000), (-1, 10)])[0])

    def test_no_forecast_ahead_or_no_flow_gives_no_word(self):
        self.assertEqual(self.word([(-30, 500), (-1, 900)]),
                         (None, 1000, None))
        self.assertEqual(self.word([(20, 900)], current=None),
                         (None, None, None))

    def test_no_flow_is_not_a_rise(self):
        self.assertEqual(self.word([(1, 0)], current=0)[0], "STEADY")


class OutlookTests(unittest.TestCase):
    def test_readings(self):
        self.assertEqual(
            strings(drawn(river_outlook, fixture_store())),
            ["ROGUE RISING", "3,150", "CFS", "FRI 10 AM", "NOW",
             "WED", "THU", "FRI", "SAT", "SUN"])

    def test_falling_and_steady(self):
        store = fixture_store()
        store.put("river_forecast", forecast((30, 700), (60, 900)), NOW)
        self.assertEqual(strings(drawn(river_outlook, store))[:4],
                         ["ROGUE FALLING", "700", "CFS", "WED 11 PM"])
        store.put("river_forecast", forecast((30, 1400)), NOW)
        self.assertEqual(strings(drawn(river_outlook, store))[:4],
                         ["ROGUE STEADY", "1,370", "CFS", "NOW"])

    def test_without_river_data_the_forecast_starts_it(self):
        store = fixture_store()
        store.put("river", store.get("river"), NOW - 13 * HOUR)
        store.put("river_forecast", forecast((0, 900), (30, 950)), NOW)
        self.assertEqual(strings(drawn(river_outlook, store))[:2],
                         ["ROGUE STEADY", "900"])

    def outlook(self, *points, river=True):
        store = fixture_store()
        if not river:
            store.put("river", store.get("river"), NOW - 13 * HOUR)
        store.put("river_forecast", forecast(*points), NOW)
        s = drawn(river_outlook, store)
        assert_readable(self, s)
        return s

    def test_a_past_point_never_stands_in_for_the_current_flow(self):
        found = strings(self.outlook((-6, 800), (5, 950), (30, 990),
                                     river=False))
        self.assertEqual(found[:3], ["ROGUE STEADY", "950", "CFS"])
        for points in (((-6, 800), (13, 950)), ((-6, 800), (-1, 900))):
            found = strings(self.outlook(*points, river=False))
            self.assertEqual(found[:4], ["THE ROGUE", "--", "CFS", "NOW"])

    def test_an_all_past_forecast_claims_nothing(self):
        s = self.outlook((-30, 500), (-1, 900))
        self.assertEqual(strings(s)[:4], ["THE ROGUE", "1,370", "CFS", "NOW"])
        self.assertFalse([at for at in lit(s) if at[0] > 110 and at[1] < 10])
        self.assertFalse([at for at, color in lit(s).items()
                          if color == gfx.snap(gfx.HOT)])

    def test_points_without_a_flow_are_passed_over(self):
        s = self.outlook((2, None), (30, 2000), (40, None))
        self.assertEqual(strings(s)[:4],
                         ["ROGUE RISING", "2,000", "CFS", "WED 11 PM"])
        s = self.outlook((2, None), (5, 900), river=False)
        self.assertEqual(strings(s)[:2], ["ROGUE STEADY", "900"])
        s = self.outlook((2, None), (30, None), river=False)
        self.assertEqual(strings(s)[:2], ["THE ROGUE", "--"])

    def test_a_single_point_forecast(self):
        self.assertEqual(strings(self.outlook((30, 2000)))[:4],
                         ["ROGUE RISING", "2,000", "CFS", "WED 11 PM"])
        self.assertEqual(strings(self.outlook((100, 2000)))[:2],
                         ["THE ROGUE", "1,370"])
        self.assertEqual(
            strings(self.outlook((2, 900), river=False))[:2],
            ["ROGUE STEADY", "900"])
        self.assertEqual(
            strings(self.outlook((-2, 900), river=False))[:2],
            ["THE ROGUE", "--"])

    def test_no_measured_line_is_drawn_past_the_last_measurement(self):
        s = self.outlook((-1, 900), river=False)
        solid = [x for (x, y), color in lit(s).items()
                 if color == gfx.snap(0x0049B6)]
        self.assertTrue(solid)
        self.assertLess(max(solid), 12)  # yesterday noon

    def test_draws_from_the_forecast_alone(self):
        store = fixture_store()
        for name in ("river", "river_week"):
            store.put(name, store.get(name), NOW - 13 * HOUR)
        s = drawn(river_outlook, store)
        self.assertIn("3,150", strings(s))
        self.assertFalse([at for at in lit(s) if at[0] < 25 and at[1] >= 28])

    def test_extremes_fit(self):
        saturday_noon = NOW + 3 * 24 * HOUR - 5 * HOUR
        for peak in (1, 9999, 58000, 100000):
            for now in (NOW, saturday_noon, saturday_noon + 5 * HOUR):
                for factor in (2, 0.5, 1):
                    with self.subTest(peak, now=now, factor=factor):
                        store = river_store(cfs=max(1, int(peak / factor)),
                                            at=now)
                        for name in ("river", "river_week"):
                            store.put(name, store.get(name), now)
                        store.put("river_forecast",
                                  [(now + 18 * HOUR, 1.0, peak)], now)
                        assert_readable(self, drawn(river_outlook, store, now))

    def test_is_still(self):
        self.assertTrue(river_outlook.STILL)
        self.assertEqual(river_outlook.NEEDS, ("river_forecast",))
        store = fixture_store()
        s = drawn(river_outlook, store)
        picture = lit(s)
        river_outlook.tick(s, store, NOW, 0.7)
        self.assertEqual(lit(s), picture)


class ChartTests(unittest.TestCase):
    def test_rows_stay_in_the_chart_whatever_the_flow(self):
        row = rivers.chart([1000, 2000], 58, 28)
        self.assertTrue(30 <= row(2000) < row(1000) <= 58)
        self.assertEqual((row(1e300), row(-1e300)), (30, 58))

    def test_a_huge_flow_beyond_the_panel_is_drawn_quickly(self):
        s = fixture_store()
        points = list(s.get("river_forecast"))
        # The first point off the right edge pulls the line on the panel up.
        at = next(i for i, point in enumerate(points)
                  if river_outlook._x(point[0], NOW) >= gfx.WIDTH)
        points[at] = (points[at][0], None, 99999000)
        s.put("river_forecast", points, NOW)
        drawn_pixels = []
        with mock.patch.object(gfx.Surface, "px", autospec=True,
                               side_effect=lambda *a: drawn_pixels.append(a)):
            drawn(river_outlook, s)
        self.assertLess(len(drawn_pixels), 5000)
        self.assertTrue(all(y >= 0 for _, _, y, _ in drawn_pixels))


class DownTheRogueTests(unittest.TestCase):
    def test_readings(self):
        self.assertEqual(
            strings(drawn(down_the_rogue, fixture_store())),
            ["THE ROGUE", "CFS", "DODGE", "1,110", "RAYGOLD", "1,260",
             "GRANTS P", "1,370", "AGNESS", "3,780",
             "APPLEGATE 147", "ILLINOIS 1,160"])

    def test_one_missing_gauge_shows_dashes_and_the_rest_draw(self):
        for values in (dict(cfs=None), dict(at=NOW - 13 * HOUR),
                       dict(at=None)):
            found = strings(drawn(down_the_rogue,
                                  river_store(("14359000",), **values)))
            self.assertEqual(found[5], "--")
            self.assertEqual(found[3], "1,110")
        found = strings(drawn(down_the_rogue, river_store(cfs=None)))
        self.assertIn("APPLEGATE --", found)

    def test_tributary_names_stay_whole_and_the_numbers_shorten(self):
        def bottom(applegate, illinois):
            store = fixture_store()
            store.get("river")["14366000"]["cfs"] = applegate
            store.get("river")["14377100"]["cfs"] = illinois
            s = drawn(down_the_rogue, store)
            left, right = sorted((b for b in s.boxes.values() if b[2] == 57),
                                 key=lambda b: b[1])
            self.assertTrue(left[1] >= 0 and right[3] <= 128)
            self.assertGreaterEqual(right[1] - left[3], 3, (left, right))
            return left[0], right[0]

        self.assertEqual(bottom(147, 100000),
                         ("APPLEGATE 147", "ILLINOIS 100,000"))
        self.assertEqual(bottom(100000, 100000),
                         ("APPLEGATE 100K", "ILLINOIS 100K"))
        self.assertEqual(bottom(12345, 99949),
                         ("APPLEGATE 12.3K", "ILLINOIS 99.9K"))
        self.assertEqual(bottom(99999, 99950),
                         ("APPLEGATE 100K", "ILLINOIS 100K"))
        for flows in ((1, 1), (None, 100000), (100000, None), (999, 100000),
                      (99999, 99999)):
            for name, text in zip(("APPLEGATE ", "ILLINOIS "),
                                  bottom(*flows)):
                self.assertTrue(text.startswith(name), text)

    def widths(self, store):
        """Rows of river in the columns by the first and last gauges."""
        s = drawn(down_the_rogue, store)
        return tuple(len([y for y in range(25, 38) if (x, y) in lit(s)])
                     for x in (6, 120))

    def test_the_river_widens_with_its_flow(self):
        low = self.widths(river_store(cfs=300))
        high = self.widths(river_store(cfs=5000))
        for a, b in zip(low, high):
            self.assertLess(a, b)
        upstream, downstream = self.widths(fixture_store())
        self.assertLess(upstream, downstream)

    def test_extremes_fit_and_the_river_stays_clear_of_the_labels(self):
        for cfs in (1, 58000, 100000, None):
            with self.subTest(cfs):
                s = drawn(down_the_rogue, river_store(cfs=cfs))
                assert_readable(self, s)
                bottom = sorted((b[1], b[3]) for b in s.boxes.values()
                                if b[2] == 57)
                self.assertGreaterEqual(bottom[1][0] - bottom[0][1], 3)
                for box in s.boxes.values():
                    self.assertTrue(box[4] <= 24 or box[2] >= 39, box)
                rows = {y for x, y in lit(s) if x in (0, 60, 127)
                        and 24 <= y < 39}
                self.assertTrue(rows)
                self.assertFalse(rows - set(range(25, 38)))

    def test_is_still(self):
        self.assertTrue(down_the_rogue.STILL)
        store = fixture_store()
        s = drawn(down_the_rogue, store)
        picture = lit(s)
        down_the_rogue.tick(s, store, NOW, 2.0)
        self.assertEqual(lit(s), picture)


if __name__ == "__main__":
    unittest.main()
