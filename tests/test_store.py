import os
import sys
import unittest

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from store import Store

PUT = 1797988800
HOUR = 3600


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.settings = {"HOME_LAT": "42.43", "HOME_LON": "-123.32"}
        self.store = Store(self.settings, {"air": 1800})

    def test_put_and_get(self):
        self.assertIsNone(self.store.get("air"))
        self.store.put("air", {"aqi": 42}, PUT)
        self.assertEqual(self.store.get("air"), {"aqi": 42})
        self.assertIs(self.store.settings, self.settings)

    def test_newer_reading_replaces_and_resets_the_age(self):
        self.store.put("air", {"aqi": 42}, PUT)
        self.store.put("air", {"aqi": 50}, PUT + 13 * HOUR)
        self.assertEqual(self.store.get("air"), {"aqi": 50})
        self.assertFalse(self.store.expired("air", PUT + 13 * HOUR))

    def test_stale_just_past_three_refreshes(self):
        self.store.put("air", {"aqi": 42}, PUT)
        self.assertFalse(self.store.stale("air", PUT + 3 * 1800))
        self.assertTrue(self.store.stale("air", PUT + 3 * 1800 + 1))

    def test_stale_after_nine_hours_at_the_latest(self):
        store = Store({}, {"snotel": 6 * HOUR})
        store.put("snotel", {}, PUT)
        self.assertFalse(store.stale("snotel", PUT + 9 * HOUR))
        self.assertTrue(store.stale("snotel", PUT + 9 * HOUR + 1))

    def test_a_reading_from_the_future_is_expired(self):
        self.store.put("air", {"aqi": 42}, PUT)
        self.assertFalse(self.store.expired("air", PUT - 300))
        self.assertTrue(self.store.expired("air", PUT - 301))
        self.assertFalse(self.store.stale("air", PUT - 301))
        self.assertIsNone(self.store.age("air", PUT - 301))

    def test_expired_just_past_12_hours(self):
        self.store.put("air", {"aqi": 42}, PUT)
        self.assertFalse(self.store.expired("air", PUT + 43200))
        self.assertTrue(self.store.expired("air", PUT + 43201))

    def test_missing_is_expired_and_not_stale(self):
        self.assertTrue(self.store.expired("air", PUT))
        self.assertFalse(self.store.stale("air", PUT))

    def test_empty_data_still_counts_as_a_reading(self):
        self.store.put("air", [], PUT)
        self.assertFalse(self.store.expired("air", PUT))


if __name__ == "__main__":
    unittest.main()
