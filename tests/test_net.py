import contextlib
import io
import os
import sys
import types
import unittest
from unittest import mock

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
    """Reconnect after 3 failures in a row. A round is over once every source
    has failed; restart after 10 rounds with no success, but never while data
    is unexpired, never within an hour of starting and never without Wi-Fi."""

    def fail(self, health, names, wifi=True, data=False, up=3600):
        return [health.failed(name, wifi, ("a", "b"), data, up)
                for name in names]

    def test_reconnect_every_three_failures(self):
        actions = self.fail(net.Health(), ["a"] * 9)
        self.assertEqual(actions, [None, None, "reconnect"] * 3)

    def test_restart_at_the_end_of_the_tenth_round(self):
        actions = self.fail(net.Health(), ["a", "b"] * 10)
        self.assertNotIn("restart", actions[:19])
        self.assertEqual(actions[19], "restart")

    def test_a_round_needs_every_source(self):
        health = net.Health()
        self.assertNotIn("restart", self.fail(health, ["a"] * 50))
        # Repeats of one source do not make rounds: b has failed only 9 times.
        self.assertNotIn("restart", self.fail(health, ["b", "a", "a"] * 9))
        self.assertIn("restart", self.fail(health, ["b"]))

    def test_success_starts_the_rounds_again(self):
        health = net.Health()
        self.fail(health, ["a", "b"] * 9)
        health.ok()
        self.assertNotIn("restart", self.fail(health, ["a", "b"] * 9))

    def test_no_restart_while_data_is_unexpired(self):
        health = net.Health()
        self.assertNotIn("restart",
                         self.fail(health, ["a", "b"] * 30, data=True))
        self.assertEqual(self.fail(health, ["a"]), ["restart"])

    def test_no_restart_within_an_hour_of_starting(self):
        health = net.Health()
        self.assertNotIn("restart",
                         self.fail(health, ["a", "b"] * 30, up=3599))
        self.assertEqual(self.fail(health, ["a"]), ["restart"])

    def test_no_restart_or_rounds_without_wifi(self):
        health = net.Health()
        self.assertNotIn("restart",
                         self.fail(health, ["a", "b"] * 30, wifi=False))
        self.assertNotIn("restart", self.fail(health, ["a", "b"] * 9))

    def test_during_failures_the_untried_sources_are_tried_too(self):
        health, s = net.Health(), store()
        s.put("b", {}, NOW)
        s.put("c", {}, NOW)
        s.tried("a", NOW)
        self.fail(health, ["a"])
        self.assertIsNone(health.choose((A, B, C), s, NOW + 1))
        source, waited = health.choose((A, B), s,
                                       NOW + config.RETRY_SECONDS + 5)
        self.assertEqual((source.NAME, waited), ("b", 5))

    def test_a_source_overdue_longer_than_the_probe_goes_first(self):
        health, s = net.Health(), store()
        s.put("b", {}, NOW)
        s.put("c", {}, NOW - 10000)
        s.tried("a", NOW)
        self.fail(health, ["a"])
        source, waited = health.choose((A, B, C), s,
                                       NOW + config.RETRY_SECONDS + 5)
        self.assertEqual(source.NAME, "c")


class FetchTests(unittest.TestCase):
    def fetch(self, date):
        class Response:
            status_code = 200
            headers = {"date": date}

            def json(self):
                return {"n": 1}

            def close(self):
                pass

        class Session:
            def get(self, url, **kwargs):
                return Response()

        source = Source("a")
        source.parse = lambda doc, settings: doc["n"]
        rtc = types.ModuleType("rtc")
        rtc.RTC = object
        out = io.StringIO()
        with mock.patch.dict(sys.modules, {"rtc": rtc}), \
                mock.patch.object(net, "_new_connection", Session), \
                contextlib.redirect_stdout(out):
            return net.fetch(source, {}), out.getvalue()

    def test_a_malformed_date_does_not_lose_the_reply(self):
        data, out = self.fetch("yesterday-ish")
        self.assertEqual(data, 1)
        self.assertIn("ValueError", out)

class HeaderTests(unittest.TestCase):
    """A source may send headers of its own, such as a key."""

    KEY = "not-a-real-key"

    class Keyed(Source):
        def headers(self, settings):
            return {"X-Key": settings["KEY"]}

        def parse(self, doc, settings):
            return doc

    def fetch(self, status=200, error=None):
        """(what was sent, the error's text, what was printed)."""
        sent = {}
        key = self.KEY

        class Response:
            status_code = status
            headers = {}

            def json(self):
                return {}

            def close(self):
                pass

        class Session:
            def get(self, url, headers, timeout):
                sent.update(url=url, headers=headers)
                if error:
                    raise error("could not send " + key)
                return Response()

        raised = ""
        out = io.StringIO()
        with mock.patch.dict(sys.modules, {"rtc": types.ModuleType("rtc")}), \
                mock.patch.object(net, "_new_connection", Session), \
                contextlib.redirect_stdout(out):
            try:
                net.fetch(self.Keyed("k"), {"KEY": key})
            except net.FetchError as failure:
                raised = str(failure)
        return sent, raised, out.getvalue()

    def test_headers_are_added_to_the_usual_ones(self):
        sent = self.fetch()[0]
        self.assertEqual(sent["headers"],
                         dict(net._HEADERS, **{"X-Key": self.KEY}))
        self.assertNotIn(self.KEY, sent["url"])
        self.assertNotIn("X-Key", net._HEADERS)

    def test_a_failure_never_says_the_key(self):
        for case, said in (({"status": 401}, "status 401"),
                           ({"status": 429}, "status 429"),
                           ({"error": OSError}, "OSError")):
            _, raised, printed = self.fetch(**case)
            self.assertEqual(raised, said)
            self.assertNotIn(self.KEY, printed)

    def test_without_the_header_setting_a_source_is_not_usable(self):
        self.assertFalse(net.usable(self.Keyed("k"), {}))
        self.assertTrue(net.usable(self.Keyed("k"), {"KEY": "x"}))


if __name__ == "__main__":
    unittest.main()
