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
import pictures
import snow
import timeutil
from fakes import NOW, fixture_store
from test_screens import (bright_beside_text, drawn, lit, overlaps, strings,
                          plain)

NAMES = ("snow_report", "mountains", "five_day", "next_24",
         "ride_saturday", "freezing_level", "snowpack", "diamond_lake")
KEYS = config.MOUNTAIN_KEYS
(snow_report, mountains, five_day, next_24, ride_saturday, freezing_level,
 snowpack, diamond_lake) = [importlib.import_module("screens." + name) for name in NAMES]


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
                                 "DIAMOND LAKE", "MT ASHLAND"])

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

    def test_snow_falls_clear_of_the_words(self):
        store = fixture_store()
        fresh(snow_report)
        s = drawn(snow_report, store)
        for i in range(60):
            snow_report.tick(s, store, NOW, i * 0.17)
            self.assertEqual(bright_beside_text(s), [])


class DiamondLakeTests(unittest.TestCase):
    def test_fixture_readings(self):
        self.assertEqual(strings(drawn(diamond_lake, fixture_store())), [
            "DIAMOND LAKE", '4"', "24 HR", '11"', "3 DAYS", '12" DEEP',
            'UP 8"', "NEXT 5 DAYS", "WED", '3"', "THU", '14"', "FRI", '1"',
            "SAT", '3"', "SUN", '1"'])

    def test_whether_the_snow_is_building_or_settling(self):
        for change, said in ((3, 'UP 3"'), (-2, 'DOWN 2"'), (0, "NO CHANGE"),
                             (None, "")):
            store = fixture_store()
            store.get("snotel")["diamond"]["change"] = change
            self.assertEqual(strings(drawn(diamond_lake, store))[6], said)

    def test_missing_readings_are_dashes_and_no_depth(self):
        store = fixture_store()
        store.put("recent_snow", {}, NOW)
        store.put("mountains", {"ashland": [(2026, 12, 22, 0, 1, 0, 3)]}, NOW)
        store.get("snotel")["diamond"]["date"] = (2026, 12, 19)
        self.assertEqual(strings(drawn(diamond_lake, store)), [
            "DIAMOND LAKE", "--", "24 HR", "--", "3 DAYS", "NEXT 5 DAYS",
            "WED", "--", "THU", "--", "FRI", "--", "SAT", "--", "SUN", "--"])

    def test_deeper_days_have_taller_banks_under_their_labels(self):
        s = drawn(diamond_lake, fixture_store())
        tops = [min(y for y in range(52, 64) if s.peek(int(i * 25.6) + 12, y))
                for i in range(5)]
        self.assertEqual(min(tops), tops[1])  # Thursday's 14 inches
        self.assertGreater(tops[2], tops[0])


class MountainComparisonTests(unittest.TestCase):
    def test_each_mountain_in_config_order(self):
        self.assertEqual(
            strings(drawn(mountains, fixture_store())),
            ["ASHLAND", '0"', "+9", "SHASTA", '0"', "+17",
             "BACHELOR", '4"', "+11", "DIAMOND", '4"', "+23"])

    def test_missing_snow_is_dashes(self):
        store = fixture_store()
        del store.get("recent_snow")["bachelor"]
        del store.get("mountains")["bachelor"]
        texts = strings(drawn(mountains, store))
        self.assertEqual(texts[6:9], ["BACHELOR", "--", "+--"])

    def heights(self, recent, coming):
        """Rows of white, and of white and blue together, at each stake."""
        store = extreme_store(coming / 5, 30, 0, 0, 0)
        store.put("recent_snow", {key: (recent.get(key, 0), None)
                                  for key in KEYS}, NOW)
        s = drawn(mountains, store)
        white = plain(snow._BANK[0]), plain(snow._BANK[1])
        blue = [plain(rgb) for rgb in mountains._COMING]
        found = []
        for i in range(4):
            column = [s.palette[s.peek(i * 32 + 12, y)] for y in range(64)]
            whites = [y for y, rgb in enumerate(column) if y > 24 and rgb in white]
            blues = [y for y, rgb in enumerate(column) if rgb in blue]
            found.append((64 - min(whites or [64]),
                          64 - min(blues + whites or [64])))
        return found

    def test_one_scale_for_all(self):
        found = self.heights({"ashland": 4, "shasta": 8}, 5)
        self.assertGreater(found[1][0], found[0][0] + 2)
        self.assertEqual(found[2][0], 0)
        for white, both in found:
            self.assertGreater(both, white)

    def test_deep_snow_is_scaled_to_fit(self):
        for inches in (30, 99, 400):
            for _, both in self.heights({"shasta": inches}, inches):
                self.assertLess(both, 34)

    def test_the_leader_is_picked_out_only_if_it_snowed(self):
        s = drawn(mountains, fixture_store())
        self.assertIn(plain(pictures.SUN), colors(s, 64, 2, 96, 7))
        self.assertNotIn(plain(pictures.SUN), colors(s, 0, 2, 64, 7))
        store = fixture_store()
        store.put("recent_snow", dict.fromkeys(KEYS, (0, 0)), NOW)
        self.assertNotIn(plain(pictures.SUN),
                         colors(drawn(mountains, store), 0, 0, 128, 64))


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
        """(picture, whether snow, whether rain falls) for that forecast."""
        store = fixture_store()
        store.get("mountains")["ashland"][4] = (
            2026, 12, 24, inches, high, 15, code)
        fresh(five_day)
        five_day.advance(store, NOW)
        drawn(five_day, store)
        falling = [rain for left, _, rain in five_day._wet if left == 25]
        return (five_day._kind(code, high, inches), False in falling,
                True in falling)

    def test_rain_at_or_below_freezing_is_not_drawn_as_rain(self):
        rain = ("rain", False, True)
        snowing = ("snow", True, False)
        plain_cloud = ("cloudy", False, False)
        for code, high, inches, picture in (
                (51, 26, 0, plain_cloud), (61, 32, 0.09, plain_cloud),
                (51, 26, 0.1, snowing), (81, 32, 3, snowing),
                (51, 33, 0, rain), (61, 33, 3, rain)):
            self.assertEqual(self.thursday(code, high, inches), picture,
                             (code, high, inches))
        for code in (56, 57, 66, 67):
            self.assertEqual(self.thursday(code, 26, 0.5), rain, code)

    def test_the_skies_in_the_file_are_the_ones_named(self):
        _, slots = pictures.read("days")
        size = five_day._COLUMN * 64
        self.assertEqual(len(slots), size * (len(five_day._KINDS) + 1))
        self.assertEqual(len({slots[at:at + size] for at in
                              range(0, len(slots), size)}), 8)
        for code in (0, 2, 3, 45, 73, 63, 95):
            self.assertIn(five_day._kind(code, 40, 0), five_day._KINDS)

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
            ["HI 49°", "LO 34°", "NOW", "11P", "5A", "11A"])

    def wet(self, snow, rain):
        """Columns that change as an hour from the sixth to the eleventh is wet."""
        store = self.store([30 + i for i in range(24)])
        rows = store.get("home")["hours"]
        for i in range(6, 12):
            rows[i] = rows[i][:2] + (snow, rain, 0, 0)
        s = drawn(next_24, store)
        first = lit(s)
        found = set()
        for i in range(1, 40):
            next_24.tick(s, store, NOW, i * 0.3)
            found |= {at[0] for at, color in set(lit(s).items()) ^ set(first.items())}
        return found

    def test_rain_and_snow_fall_only_in_their_hours(self):
        for snow, rain in ((0.2, 0), (0, 0.1), (0.2, 0.1)):
            columns = self.wet(snow, rain)
            self.assertTrue(columns)
            self.assertTrue(all(31 <= x <= 64 for x in columns), columns)
        self.assertEqual(self.wet(0, 0), set())

    def test_the_days_snow_is_added_up(self):
        self.assertIn('SNOW 5"', strings(drawn(next_24,
                                               self.store([30] * 24, 0.2))))
        self.assertNotIn("SNOW", " ".join(strings(
            drawn(next_24, self.store([30] * 24, 0.01)))))

    def test_hours_already_past_are_left_out(self):
        store = self.store([90] * 5 + [30] * 19, arrived=NOW - 5 * 3600)
        for i, row in enumerate(store.get("home")["hours"]):
            store.get("home")["hours"][i] = (row[0] - 5 * 3600,) + row[1:]
        texts = strings(drawn(next_24, store))
        self.assertIn("HI 30°", texts)

    def test_no_hours_at_all(self):
        self.assertEqual(strings(drawn(next_24, self.store([]))),
                         ["HI --", "LO --"])

    def test_the_sky_starts_at_this_hour(self):
        noon = timeutil.parse_iso("2026-12-22T20:00Z")
        for now, bright in ((noon, True), (noon + 12 * 3600, False)):
            store = self.store([30] * 24)
            s = drawn(next_24, store, now)
            blue = [s._colors[s.bitmap[x, 14]] & 255 for x in range(4)]
            self.assertEqual(sum(blue) > 40, bright, blue)


class RideSaturdayTests(unittest.TestCase):
    def test_fixture_ranking(self):
        self.assertEqual(
            strings(drawn(ride_saturday, fixture_store())),
            ["MT SHASTA", '10"', "NEW", "1 HR 45", "RIDE SATURDAY",
             "ASHLAND", '5"', "1 HR", "BACHELOR", '9"', "3 HR 30"])

    def test_the_picture_is_of_the_pick(self):
        def above(s):
            return [s.peek(x, y) for y in range(20, 34) for x in range(90, 128)]

        shasta = drawn(ride_saturday, fixture_store())
        store = fixture_store()
        days = store.get("mountains")
        days["bachelor"] = [row[:3] + (50,) + row[4:] for row in days["bachelor"]]
        bachelor = drawn(ride_saturday, store)
        self.assertEqual(strings(bachelor)[0], "MT BACHELOR")
        self.assertNotEqual(above(shasta), above(bachelor))

    def test_no_picture_and_dashes_without_a_forecast(self):
        store = fixture_store()
        store.put("mountains", {}, NOW)
        s = drawn(ride_saturday, store)
        self.assertEqual(strings(s).count("--"), 3)
        first = lit(s)
        self.assertLess(len(first), 600)
        ride_saturday.tick(s, store, NOW, 2.0)
        self.assertEqual(lit(s), first)


class FreezingLevelTests(unittest.TestCase):
    def store(self, feet):
        store = fixture_store()
        store.put("freezing",
                  {key: [(NOW + 3600, feet)] for key in KEYS}, NOW)
        return store

    def test_warmest_point_of_the_next_two_days(self):
        self.assertEqual(
            strings(drawn(freezing_level, fixture_store())),
            ["FREEZING LEVEL", "NEXT 48H", "ASHL", "5.3K", "SHAS", "5.4K",
             "BACH", "5.7K", "DIAM", "4.9K"])

    def test_points_past_or_beyond_two_days_are_not_used(self):
        store = self.store(1000)
        for key in KEYS:
            store.get("freezing")[key] += [(NOW - 60, 9000),
                                           (NOW + 49 * 3600, 9000)]
        self.assertEqual(strings(drawn(freezing_level, store)).count("1.0K"),
                         4)

    def test_the_line_against_each_base_and_top(self):
        def row(i, feet):
            drawn(freezing_level, self.store(feet))
            return freezing_level._line[freezing_level._PLACES[i][1]]

        for i, key in enumerate(KEYS):
            mountain = config.MOUNTAINS[key]
            base, top = mountain["base_ft"], mountain["top_ft"]
            summit = freezing_level._PLACES[i][2]
            self.assertGreaterEqual(row(i, base), freezing_level._BASE, key)
            self.assertLess(row(i, base + 50), freezing_level._BASE, key)
            self.assertAlmostEqual(row(i, (base + top) / 2),
                                   (freezing_level._BASE + summit) / 2, delta=1)
            self.assertLessEqual(row(i, top), summit, key)

    def test_a_name_is_orange_where_it_rains_at_the_base(self):
        s = drawn(freezing_level, self.store(5600))  # above two of the bases
        hot = [plain(pictures.HOT) in colors(s, i * 32, 51, i * 32 + 32, 56)
               for i in range(4)]
        self.assertEqual(hot, [False, True, False, True])

    def test_snow_falls_above_the_line_and_rain_below(self):
        store = self.store(6400)
        s = drawn(freezing_level, store)
        first = lit(s)
        kinds = set()
        for i in range(40):
            freezing_level.tick(s, store, NOW, i * 0.21)
            for (x, y), rgb in lit(s).items():
                if first.get((x, y)) == rgb:
                    continue
                if rgb == plain(freezing_level._RAIN):
                    self.assertGreater(y, freezing_level._line[x])
                    kinds.add("rain")
                elif rgb == plain(pictures.WHITE):
                    self.assertLess(y, freezing_level._line[x])
                    kinds.add("snow")
        self.assertEqual(kinds, {"rain", "snow"})

    def test_a_mountain_with_no_levels_shows_dashes(self):
        store = fixture_store()
        del store.get("freezing")["shasta"]
        texts = strings(drawn(freezing_level, store))
        self.assertEqual(texts[4:6], ["SHAS", "--"])
        self.assertIn("DIAM", texts)
        self.assertEqual({row is None for row in freezing_level._line[32:64]},
                         {True})


class SnowpackTests(unittest.TestCase):
    def test_percent_of_median(self):
        self.assertEqual(
            strings(drawn(snowpack, fixture_store())),
            ["ASHLAND", "NORMAL", "41%", "DIAMOND LK", "NORMAL", "35%",
             "BACHELOR", "NORMAL", "51%"])

    def test_no_percent_without_a_median_or_a_current_date(self):
        store = fixture_store()
        data = store.get("snotel")
        data["ashland"]["median"] = 0
        data["bachelor"]["median"] = None
        data["diamond"]["swe_date"] = (2026, 12, 19)  # the depth is current
        self.assertEqual(strings(drawn(snowpack, store)).count("--"), 3)

    def test_a_missing_depth_does_not_hide_the_percent(self):
        store = fixture_store()
        store.get("snotel")["diamond"].update(depth=None, date=None)
        self.assertIn("35%", strings(drawn(snowpack, store)))


    def test_a_normal_year_reaches_the_dashed_line(self):
        def top(percent):
            """The first row of snow left of the trees."""
            s = drawn(snowpack, extreme_store(0, 30, 0, 0, percent))
            return min([y for y in range(8, 64)
                        if s.palette[s.peek(14, y)] >> 16 > 150 and y > 34
                        or s.palette[s.peek(25, y)] >> 16 > 150
                        and not 15 <= y <= 24] or [64])

        self.assertAlmostEqual(top(100), snowpack._NORMAL, delta=3)
        self.assertGreater(top(50), top(100) + 12)
        self.assertGreaterEqual(top(400), 16)


def extreme_store(inches, temp, depth, feet, percent):
    store = fixture_store()
    store.put("mountains", {
        key: [(2026, 12, day, inches, temp, temp, 75)
              for day in range(20, 30)] for key in KEYS}, NOW)
    store.put("recent_snow", dict.fromkeys(KEYS, (inches, inches)), NOW)
    store.put("freezing", {
        key: [(NOW + 3600, feet),
              (timeutil.parse_iso("2026-12-26T20:00"), feet)]
        for key in KEYS}, NOW)
    station = {"depth": depth, "change": -99, "swe": percent, "median": 100,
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
                freezing_level, snowpack, diamond_lake)):
            for case in cases:
                store = extreme_store(*case)
                key = None
                for _ in KEYS:  # every mountain's turn
                    if hasattr(screen, "advance"):
                        screen.advance(store, NOW)
                    with self.subTest(name, case=case):
                        s = drawn(screen, store)
                        if screen is not next_24:
                            self.assertEqual(bright_beside_text(s), [])
                        boxes = list(s.boxes.values())
                        for i, a in enumerate(boxes):
                            self.assertGreaterEqual(a[1], 0, a)
                            self.assertGreaterEqual(a[2], 0, a)
                            self.assertLessEqual(a[3], 128, a)
                            self.assertLessEqual(a[4], 64, a)
                            for b in boxes[i + 1:]:
                                self.assertFalse(overlaps(a, b), (a, b))


class SettingsTests(unittest.TestCase):
    def test_which_screens_downloads_may_hold_up(self):
        for name in NAMES:
            screen = importlib.import_module("screens." + name)
            self.assertEqual(
                getattr(screen, "STILL", False),
                name not in ("snow_report", "next_24", "diamond_lake"), name)

    def test_needs_and_uses(self):
        self.assertEqual(snow_report.NEEDS, ("mountains",))
        self.assertEqual(snow_report.USES,
                         ("recent_snow", "snotel", "shasta"))
        self.assertEqual(mountains.USES, ("recent_snow",))
        self.assertEqual(ride_saturday.USES, ("freezing",))
        self.assertEqual(next_24.NEEDS, ("home",))


if __name__ == "__main__":
    unittest.main()
