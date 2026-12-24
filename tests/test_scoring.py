"""Ride scores and what the snow screens share."""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)
sys.path.append(os.path.join(ROOT, "tools"))

import config
import scoring
import snow
import timeutil
from fakes import NOW, fixture_store

TUESDAY = NOW  # Dec 22 2026, 5:20 PM Pacific
SATURDAY = timeutil.parse_iso("2026-12-26T16:00")  # 8 AM Pacific
SUNDAY = timeutil.parse_iso("2026-12-27T20:00")
SATURDAY_NOON = timeutil.parse_iso("2026-12-26T20:00")
KEYS = config.MOUNTAIN_KEYS


def snowfall(store, inches, days=(24, 25), arrived=TUESDAY):
    """Set the mountains' forecast: inches[key] on each of those days."""
    store.put("mountains", {
        key: [(2026, 12, day, amount / len(days), 30, 10, 73)
              for day in days]
        for key, amount in inches.items()}, arrived)


def levels(store, feet, at=SATURDAY_NOON, arrived=TUESDAY):
    store.put("freezing", {key: [(at, feet)] for key in KEYS}, arrived)


def store_with(inches, feet=1000):
    store = fixture_store()
    snowfall(store, inches)
    levels(store, feet)
    return store


EXAMPLE = dict(ashland=5, shasta=8, bachelor=10, diamond=14)


class RideTests(unittest.TestCase):
    def test_new_snow_less_two_points_an_hour(self):
        self.assertEqual(scoring.ride(8, 1.75, 4000, 5500), 4.5)

    def test_five_points_off_for_rain_at_the_base(self):
        self.assertEqual(scoring.ride(14, 5, 5000, 4528), -1)
        self.assertEqual(scoring.ride(14, 5, 4528, 4528), 4)

    def test_no_penalty_without_a_freezing_level(self):
        self.assertEqual(scoring.ride(14, 5, None, 4528), 4)


class RankTests(unittest.TestCase):
    def ranked(self, store, now=TUESDAY):
        return [key for key, _, _ in scoring.rank(store, now)]

    def test_best_first_and_ties_keep_config_order(self):
        ranked = scoring.rank(store_with(EXAMPLE), TUESDAY)
        self.assertEqual(ranked, [("shasta", 8, 4.5), ("ashland", 5, 3),
                                  ("bachelor", 10, 3)])

    def test_a_place_without_lifts_is_not_ranked(self):
        self.assertNotIn("diamond", self.ranked(
            store_with(dict(EXAMPLE, diamond=99))))

    def test_only_thursday_and_friday_count(self):
        store = fixture_store()
        store.put("mountains", {
            key: [(2026, 12, day, 50 if day in (23, 26) else 1, 30, 10, 73)
                  for day in range(22, 28)] for key in KEYS}, TUESDAY)
        self.assertEqual({inches for _, inches, _
                          in scoring.rank(store, TUESDAY)}, {2})

    def test_on_a_saturday_it_scores_that_day(self):
        store = store_with(EXAMPLE)
        self.assertEqual(self.ranked(store, SATURDAY)[0], "shasta")
        self.assertEqual(scoring.rank(store, SATURDAY)[0][1], 8)

    def test_on_a_sunday_it_looks_to_the_next_week(self):
        store = fixture_store()
        snowfall(store, EXAMPLE, (31,))
        snowfall(store, EXAMPLE, (24, 25))
        self.assertEqual({inches for _, inches, _
                          in scoring.rank(store, SUNDAY)}, {None})

    def test_a_missing_day_means_no_score_and_last_place(self):
        store = store_with(EXAMPLE)
        data = store.get("mountains")
        del data["shasta"][1]  # Friday
        del data["ashland"]
        ranked = scoring.rank(store, TUESDAY)
        self.assertEqual([key for key, _, _ in ranked],
                         ["bachelor", "ashland", "shasta"])
        self.assertEqual(ranked[1:], [("ashland", None, None),
                                      ("shasta", None, None)])

    def test_saturday_noon_rain_costs_five_points(self):
        store = store_with(EXAMPLE)
        store.get("freezing")["shasta"] = [(SATURDAY_NOON, 6000)]
        self.assertEqual(self.ranked(store)[-1], "shasta")

    def test_only_a_level_within_six_hours_of_saturday_noon_counts(self):
        for hours, score in ((6, -0.5), (-6, -0.5), (7, 4.5), (-7, 4.5)):
            store = store_with(EXAMPLE)
            levels(store, 9000, SATURDAY_NOON + hours * 3600)
            scores = {key: s for key, _, s in scoring.rank(store, TUESDAY)}
            self.assertEqual(scores["shasta"], score, hours)

    def test_the_nearest_level_is_the_one_used(self):
        store = store_with(EXAMPLE)
        store.get("freezing")["shasta"] = [
            (SATURDAY_NOON - 6 * 3600, 9000), (SATURDAY_NOON, 1000),
            (SATURDAY_NOON + 6 * 3600, 9000)]
        self.assertEqual(self.ranked(store)[0], "shasta")

    def test_old_freezing_levels_are_not_used(self):
        store = store_with(EXAMPLE)
        levels(store, 9000, arrived=TUESDAY - 13 * 3600)
        self.assertEqual(scoring.rank(store, TUESDAY)[0][2], 4.5)


class SharedTests(unittest.TestCase):
    def test_five_day_total_is_tomorrow_and_the_four_days_after(self):
        store = fixture_store()
        store.put("mountains", {"ashland": [
            (2026, 12, day, 100 if day in (22, 28) else 1, 30, 10, 73)
            for day in range(20, 30)]}, TUESDAY)
        self.assertEqual(snow.five_day_total(store, "ashland", TUESDAY), 5)
        del store.get("mountains")["ashland"][5]  # the 25th
        self.assertIsNone(snow.five_day_total(store, "ashland", TUESDAY))
        self.assertIsNone(snow.five_day_total(store, "shasta", TUESDAY))

    def test_recent_snow_is_none_when_missing_or_old(self):
        store = fixture_store()
        self.assertAlmostEqual(
            snow.recent_snow(store, "diamond", TUESDAY), 3.692)
        self.assertGreater(snow.three_days(store, "diamond", TUESDAY), 3.692)
        del store.get("recent_snow")["diamond"]
        self.assertIsNone(snow.recent_snow(store, "diamond", TUESDAY))
        self.assertIsNone(snow.three_days(store, "diamond", TUESDAY))
        self.assertIsNone(
            snow.recent_snow(store, "bachelor", TUESDAY + 13 * 3600))

    def test_turns_go_round_the_mountains_that_have_data(self):
        store = fixture_store()
        del store.get("mountains")["shasta"]
        key, seen = None, []
        for _ in range(4):
            key = snow.next_mountain(key, store)
            seen.append(key)
        self.assertEqual(seen, ["ashland", "bachelor", "diamond", "ashland"])
        store.put("mountains", {}, TUESDAY)
        self.assertEqual(snow.next_mountain(None, store), "ashland")

    def test_a_station_date_is_current_for_two_days(self):
        for date, current in (((2026, 12, 22), True), ((2026, 12, 20), True),
                              ((2026, 12, 19), False), (None, False)):
            self.assertEqual(snow.current(date, TUESDAY), current, date)


class BestWindowTests(unittest.TestCase):
    RISE = timeutil.parse_iso("2026-12-22T15:39")  # 7:39 AM Pacific
    SET = timeutil.parse_iso("2026-12-23T00:43")  # 4:43 PM

    def hours(self, temp=lambda h: 60, snow=0, rain=0, wind=5):
        start = timeutil.parse_iso("2026-12-22T08:00")  # local midnight
        return [(start + h * 3600, temp(h), snow, rain, wind, 0)
                for h in range(24)]

    def window(self, hours, aqi=42):
        return scoring.best_window(hours, aqi, self.RISE, self.SET)

    def test_a_day_that_peaks_in_the_afternoon(self):
        start, end, scores = self.window(
            self.hours(temp=lambda h: 44 - 3 * abs(h - 13.5)))
        self.assertEqual((start, end), (13, 15))
        # Daylight hours only: 8 AM to 4 PM.
        self.assertEqual([timeutil.local(epoch)[3] for epoch, _ in scores],
                         list(range(8, 17)))

    def test_all_hours_wet(self):
        start, end, scores = self.window(self.hours(rain=0.01))
        self.assertEqual((start, end), (8, 10))
        self.assertEqual({score for _, score in scores}, {60})
        self.assertEqual({score for _, score in
                          self.window(self.hours(snow=0.1))[2]}, {60})

    def test_points_off(self):
        def score(temp=60, wind=5, aqi=42):
            hours = self.hours(temp=lambda h: temp, wind=wind)
            return self.window(hours, aqi)[2][0][1]

        self.assertEqual(score(), 100)
        self.assertEqual((score(temp=45), score(temp=40), score(temp=80)),
                         (100, 90, 90))
        self.assertEqual((score(wind=10), score(wind=15)), (100, 85))
        self.assertEqual((score(aqi=50), score(aqi=90), score(aqi=None)),
                         (100, 80, 100))
        self.assertEqual(score(temp=-8, wind=100, aqi=500), 0)

    def test_the_window_ends_by_sunset_to_the_nearest_hour(self):
        late = lambda h: 30 + h  # the later the better
        for sets, end in (("2026-12-23T00:43", 17), ("2026-12-23T00:20", 16)):
            found = scoring.best_window(
                self.hours(temp=late), None, self.RISE,
                timeutil.parse_iso(sets))
            self.assertEqual(found[1], end, sets)

    def test_two_hours_must_touch(self):
        day = self.hours()[8:]  # from 8 AM, the first daylight hour
        self.assertIsNone(self.window(day[:1]))
        self.assertIsNone(self.window([day[0], day[2]]))
        self.assertEqual(self.window([day[0], day[2], day[3]])[:2], (10, 12))


if __name__ == "__main__":
    unittest.main()
