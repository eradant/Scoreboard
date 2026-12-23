import datetime
import os
import sys
import unittest
import zoneinfo

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import timeutil

UTC = datetime.timezone.utc
PACIFIC = zoneinfo.ZoneInfo("America/Los_Angeles")
DEC_22_EVENING = 1797988800  # 2026-12-22 17:20 Pacific


def utc(year, month, day, hour=0, minute=0, second=0):
    moment = datetime.datetime(year, month, day, hour, minute, second, tzinfo=UTC)
    return int(moment.timestamp())


class ParseTests(unittest.TestCase):
    def test_parse_iso_utc_offset(self):
        self.assertEqual(timeutil.parse_iso("2026-12-23T01:20:00+00:00"), DEC_22_EVENING)

    def test_parse_iso_variants(self):
        for text in (
            "2026-12-23T01:20:00Z",
            "2026-12-23T01:20Z",
            "2026-12-23T01:20+00:00",
            "2026-12-23T01:20:00.123456Z",
            "2026-12-22T17:20:00.000-08:00",
            "2026-12-23T02:50:00+01:30",
            "2026-12-23T01:20",
        ):
            with self.subTest(text=text):
                self.assertEqual(timeutil.parse_iso(text), DEC_22_EVENING)

    def test_parse_iso_offset_of_hours_alone(self):
        for text in ("2026-12-23T06:20:00+05", "2026-12-23T06:20+0500",
                     "2026-12-22T17:20-08"):
            with self.subTest(text=text):
                self.assertEqual(timeutil.parse_iso(text), DEC_22_EVENING)

    def test_parse_iso_keeps_seconds_as_an_integer(self):
        result = timeutil.parse_iso("2026-12-23T01:20:59Z")
        self.assertIsInstance(result, int)
        self.assertEqual(result, DEC_22_EVENING + 59)

    def test_parse_http_date(self):
        self.assertEqual(
            timeutil.parse_http_date("Wed, 23 Dec 2026 01:20:07 GMT"), DEC_22_EVENING + 7
        )


class BadInputTests(unittest.TestCase):
    def test_parse_iso_rejects_non_strings(self):
        for bad in (None, 20261223, 1.5, ["2026-12-23T01:20"], {}):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    timeutil.parse_iso(bad)

    def test_parse_http_date_rejects_unknown_month(self):
        for month in ("Foo", "anF", "De", "JanFeb"):
            with self.subTest(month=month):
                with self.assertRaises(ValueError):
                    timeutil.parse_http_date(
                        "Wed, 23 %s 2026 01:20:07 GMT" % month)


class LocalTests(unittest.TestCase):
    def test_winter_evening(self):
        self.assertEqual(timeutil.local(DEC_22_EVENING), (2026, 12, 22, 17, 20, 1))

    def test_spring_forward_2027(self):
        self.assertEqual(timeutil.local(utc(2027, 3, 14, 9, 59))[3:5], (1, 59))
        self.assertEqual(timeutil.local(utc(2027, 3, 14, 10, 0))[3:5], (3, 0))

    def test_fall_back_2027(self):
        self.assertEqual(timeutil.local(utc(2027, 11, 7, 8, 59))[3:5], (1, 59))
        self.assertEqual(timeutil.local(utc(2027, 11, 7, 9, 0))[3:5], (1, 0))

    def test_matches_system_time_zone_across_several_years(self):
        step = 3600 * 7 + 60 * 13  # walks through every hour of the day
        for epoch in range(utc(2026, 1, 1), utc(2031, 1, 1), step):
            expected = datetime.datetime.fromtimestamp(epoch, PACIFIC)
            self.assertEqual(
                timeutil.local(epoch),
                (expected.year, expected.month, expected.day,
                 expected.hour, expected.minute, expected.weekday()),
                epoch,
            )


class CalendarTests(unittest.TestCase):
    def test_next_saturday(self):
        self.assertEqual(timeutil.next_saturday(DEC_22_EVENING), (2026, 12, 26))

    def test_next_saturday_crosses_the_year(self):
        self.assertEqual(timeutil.next_saturday(utc(2026, 12, 31, 20)), (2027, 1, 2))

    def test_saturday_returns_itself_by_pacific_date(self):
        # 03:00 UTC Sunday is still Saturday evening in Oregon.
        self.assertEqual(timeutil.next_saturday(utc(2026, 12, 27, 3)), (2026, 12, 26))

    def test_days_until_next_year(self):
        self.assertEqual(timeutil.days_until(DEC_22_EVENING, 1, 3), 12)

    def test_days_until_february_29_in_a_common_year_is_march_1(self):
        self.assertEqual(timeutil.days_until(DEC_22_EVENING, 2, 29),
                         timeutil.days_until(DEC_22_EVENING, 3, 1))

    def test_days_until_today_is_zero(self):
        # DEC_22_EVENING is already Dec 23 in UTC.
        self.assertEqual(timeutil.days_until(DEC_22_EVENING, 12, 22), 0)

    def test_days_until_a_date_just_passed(self):
        self.assertEqual(timeutil.days_until(DEC_22_EVENING, 12, 21), 364)


class SkyTests(unittest.TestCase):
    def assert_within(self, actual, expected, seconds):
        self.assertLessEqual(abs(actual - expected), seconds, actual - expected)

    def test_winter_sunrise_and_sunset(self):
        rise, sets = timeutil.sun(2026, 12, 22, 42.43, -123.32)
        self.assertIsInstance(rise, int)
        self.assertIsInstance(sets, int)
        self.assert_within(rise, utc(2026, 12, 22, 15, 39), 180)
        self.assert_within(sets, utc(2026, 12, 23, 0, 43), 180)

    def test_summer_sunrise_and_sunset(self):
        rise, sets = timeutil.sun(2027, 6, 21, 42.43, -123.32)
        self.assert_within(rise, utc(2027, 6, 21, 12, 36), 180)
        self.assert_within(sets, utc(2027, 6, 22, 3, 52), 180)

    def test_dates_either_side_of_today(self):
        late = utc(2027, 1, 1, 7, 30)  # 11:30 PM on Dec 31
        self.assertEqual(timeutil.date(late), (2026, 12, 31))
        self.assertEqual(timeutil.date(late, 1), (2027, 1, 1))
        self.assertEqual(timeutil.date(late, -2), (2026, 12, 29))
        # Across the spring clock change, from just before midnight.
        self.assertEqual(timeutil.date(utc(2027, 3, 14, 7, 30), 1),
                         (2027, 3, 14))
        self.assertEqual(timeutil.local(timeutil.noon(late))[3], 12)

    def test_moon_near_full(self):
        percent_lit, waxing = timeutil.moon(DEC_22_EVENING)
        self.assertIsInstance(percent_lit, int)
        self.assertGreaterEqual(percent_lit, 97)
        self.assertLessEqual(percent_lit, 100)
        self.assertTrue(waxing)

    def test_moon_new_and_waning(self):
        # Published new moon 2027-01-07 20:24, last quarter 2027-01-29 10:55 UTC.
        self.assertLessEqual(timeutil.moon(utc(2027, 1, 7, 20, 24))[0], 1)
        percent_lit, waxing = timeutil.moon(utc(2027, 1, 29, 10, 55))
        self.assertLessEqual(abs(percent_lit - 50), 8)
        self.assertFalse(waxing)


if __name__ == "__main__":
    unittest.main()
