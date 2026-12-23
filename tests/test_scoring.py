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


EXAMPLE = dict(ashland=5, shasta=8, bachelor=10, meadows=14)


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
        self.assertEqual(ranked, [("shasta", 8, 4.5), ("meadows", 14, 4),
                                  ("ashland", 5, 3), ("bachelor", 10, 3)])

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
                         ["meadows", "bachelor", "ashland", "shasta"])
        self.assertEqual(ranked[2:], [("ashland", None, None),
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
            snow.recent_snow(store, "meadows", TUESDAY), 3.692)
        del store.get("recent_snow")["meadows"]
        self.assertIsNone(snow.recent_snow(store, "meadows", TUESDAY))
        self.assertIsNone(
            snow.recent_snow(store, "bachelor", TUESDAY + 13 * 3600))

    def test_turns_go_round_the_mountains_that_have_data(self):
        store = fixture_store()
        del store.get("mountains")["shasta"]
        key, seen = None, []
        for _ in range(4):
            key = snow.next_mountain(key, store)
            seen.append(key)
        self.assertEqual(seen, ["ashland", "bachelor", "meadows", "ashland"])
        store.put("mountains", {}, TUESDAY)
        self.assertEqual(snow.next_mountain(None, store), "ashland")

    def test_a_station_date_is_current_for_two_days(self):
        for date, current in (((2026, 12, 22), True), ((2026, 12, 20), True),
                              ((2026, 12, 19), False), (None, False)):
            self.assertEqual(snow.current(date, TUESDAY), current, date)


if __name__ == "__main__":
    unittest.main()
