import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)

import config
import net
from store import Store

NOW = 1797988800


class Source:
    def __init__(self, name, refresh=900, needs=None):
        self.NAME = name
        self.REFRESH_S = refresh
        self._needs = needs

    def url(self, settings, now):
        if self._needs:
            settings[self._needs]
        return "http://example.invalid/" + self.NAME


A, B, C = Source("a"), Source("b"), Source("c", 3600)


def store():
    return Store({}, {"a": 900, "b": 900, "c": 3600})


class DueTests(unittest.TestCase):
    def test_never_fetched_is_due_in_order(self):
        self.assertIs(net.due((A, B), store(), NOW), A)

    def test_due_after_the_refresh_time(self):
        s = store()
        s.put("a", {}, NOW)
        self.assertIsNone(net.due((A,), s, NOW + 899))
        self.assertIs(net.due((A,), s, NOW + 900), A)
        self.assertEqual(net.overdue(A, s, NOW + 1000), 100)

    def test_the_longest_overdue_goes_first(self):
        s = store()
        s.put("a", {}, NOW - 1000)
        s.put("b", {}, NOW - 2000)
        self.assertIs(net.due((A, B), s, NOW), B)

    def test_a_failure_waits_before_the_next_try(self):
        s = store()
        s.tried("a", NOW)
        self.assertIs(net.due((A, B), s, NOW + 1), B)
        self.assertIsNone(net.due((A,), s, NOW + config.RETRY_SECONDS - 1))
        self.assertIs(net.due((A,), s, NOW + config.RETRY_SECONDS), A)
        s.put("a", {}, NOW + 90)
        self.assertIsNone(net.due((A,), s, NOW + 200))

    def test_urgent_only_in_the_last_hour_before_data_expires(self):
        s = store()
        s.put("a", {}, NOW)
        soon = NOW + config.EXPIRE_SECONDS - config.URGENT_SECONDS
        self.assertIsNone(net.urgent((A, B), s, soon - 1))
        self.assertIs(net.urgent((A, B), s, soon), A)
        self.assertIsNone(
            net.urgent((A,), s, NOW + config.EXPIRE_SECONDS + 1))
        s.tried("a", soon)
        self.assertIsNone(net.urgent((A,), s, soon + 1))

    def test_sources_missing_a_setting_are_not_usable(self):
        source = Source("home", needs="HOME_LAT")
        self.assertFalse(net.usable(source, {}))
        self.assertTrue(net.usable(source, {"HOME_LAT": "1"}))


class HealthTests(unittest.TestCase):
    def fail(self, health, names, connected=True, every=("a", "b")):
        return [health.failed(name, connected, every) for name in names]

    def test_reconnect_every_three_then_restart_after_ten(self):
        actions = self.fail(net.Health(), ["a", "b"] * 5)
        self.assertEqual(actions, [None, None, "reconnect"] * 3 + ["restart"])

    def test_success_starts_the_count_again(self):
        health = net.Health()
        self.fail(health, ["a", "b"])
        health.ok()
        self.assertEqual(self.fail(health, ["a", "b"]), [None, None])

    def test_no_restart_while_some_source_has_not_failed(self):
        self.assertNotIn("restart", self.fail(net.Health(), ["a"] * 30))

    def test_no_restart_without_wifi(self):
        actions = self.fail(net.Health(), ["a", "b"] * 10, connected=False)
        self.assertNotIn("restart", actions)

    def test_during_failures_the_untried_sources_are_tried_too(self):
        health, s = net.Health(), store()
        s.put("b", {}, NOW)
        s.put("c", {}, NOW)
        s.tried("a", NOW)
        health.failed("a", True, ("a", "b", "c"))
        self.assertIsNone(health.choose((A, B, C), s, NOW + 1))
        source, waited = health.choose((A, B, C), s,
                                       NOW + config.RETRY_SECONDS + 5)
        self.assertEqual((source.NAME, waited), ("b", 5))


if __name__ == "__main__":
    unittest.main()
