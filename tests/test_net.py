import calendar
import contextlib
import io
import os
import sys
import time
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


A, B, C, D = Source("a"), Source("b"), Source("c", 3600), Source("d", 21600)
MINUTE = 60


def store(**ages):
    """A store with a reading of that age for each source named."""
    made = Store({}, {s.NAME: s.REFRESH_S for s in (A, B, C, D)})
    for name, age in ages.items():
        made.put(name, {}, NOW - age)
    return made


class DueTests(unittest.TestCase):
    def test_due_after_the_refresh_time(self):
        self.assertIsNone(net.overdue(A, store(a=899), NOW))
        self.assertEqual(net.overdue(A, store(a=1000), NOW), 100)

    def test_never_fetched_or_from_the_future_is_long_overdue(self):
        self.assertGreater(net.overdue(A, store(), NOW), 86400)
        self.assertGreater(net.overdue(A, store(a=-301), NOW), 86400)
        self.assertIsNone(net.overdue(A, store(a=-300), NOW))

    def test_urgent_from_an_hour_before_data_expires(self):
        soon = config.EXPIRE_SECONDS - config.URGENT_SECONDS
        self.assertFalse(net.urgent(A, store(a=soon - 1), NOW))
        for made in (store(a=soon), store(a=config.EXPIRE_SECONDS + 1),
                     store(a=-301), store()):
            self.assertTrue(net.urgent(A, made, NOW))

    def test_sources_missing_a_setting_are_not_usable(self):
        source = Source("home", needs="HOME_LAT")
        self.assertFalse(net.usable(source, {}))
        self.assertTrue(net.usable(source, {"HOME_LAT": "1"}))

    def test_a_service_is_the_domain_whatever_the_host(self):
        for url, service in (
                ("https://api.open-meteo.com/v1/forecast?x=a.b/c", "open-meteo.com"),
                ("https://air-quality-api.open-meteo.com/v1", "open-meteo.com"),
                ("https://api.water.noaa.gov/nwps", "noaa.gov")):
            source = Source("a")
            source.url = lambda settings, now: url
            self.assertEqual(net.service(source, {}), service)


class HealthTests(unittest.TestCase):
    """Times are seconds since the board started."""

    def setUp(self):
        self.health = net.Health()

    def choose(self, sources, made, up):
        choice = self.health.choose(sources, made, NOW, up)
        return choice and choice[0].NAME

    def failing(self, source, up, service=None, limited=False):
        self.health.failed(source, service or source.NAME, up, limited)

    def go_offline(self, up=0):
        for source in (A, B, C):
            self.failing(source, up)

    def test_the_longest_overdue_goes_first(self):
        made = store(a=1000, b=2000, c=0)
        self.assertEqual(self.choose((A, B, C), made, 0), "b")
        self.assertEqual(self.choose((A, B, C), store(b=5000), 0), "a")
        self.assertIsNone(self.choose((A, B), store(a=0, b=0), 0))

    def test_one_that_failed_comes_after_the_others(self):
        self.failing(A, 0)
        made = store(a=90000, b=1000)
        self.assertEqual(self.choose((A, B), made, 3600), "b")
        self.assertEqual(self.choose((A, B), store(a=90000, b=0), 3600), "a")

    def test_a_source_that_keeps_failing_waits_longer_each_time(self):
        up = 0
        for minutes in (1, 2, 5, 15, 60, 60, 60):
            self.failing(A, up)
            self.assertIsNone(self.choose((A,), store(),
                                          up + minutes * MINUTE - 1))
            up += minutes * MINUTE
            self.assertEqual(self.choose((A,), store(), up), "a")
        self.health.ok(A, up)
        self.failing(A, up)
        self.assertEqual(self.choose((A,), store(), up + MINUTE), "a")

    def test_too_many_requests_waits_at_least_the_refresh_time(self):
        self.failing(D, 0, limited=True)
        self.assertIsNone(self.choose((D,), store(), 21599))
        self.assertEqual(self.choose((D,), store(), 21600), "d")
        for _ in range(5):  # the longer of the two waits
            self.failing(A, 0, limited=True)
        self.assertIsNone(self.choose((A,), store(), 3599))

    def test_one_broken_service_is_not_an_outage(self):
        for source in (A, B, C, D) * 5:
            self.failing(source, 0, "open-meteo.com")
        self.assertFalse(self.health.offline())
        self.assertIsNone(self.health.remedy(0, False))

    def test_a_success_between_failures_means_no_outage(self):
        self.failing(A, 0)
        self.failing(B, 0)
        self.health.ok(D, 0)
        self.failing(C, 0)
        self.assertFalse(self.health.offline())

    def test_an_outage_has_one_try_every_five_minutes_from_all_in_turn(self):
        self.go_offline()
        everything = (A, B, C, D)
        tried, up = [], 0
        for _ in range(8):
            self.assertIsNone(self.choose(everything, store(),
                                          up + 5 * MINUTE - 1))
            up += 5 * MINUTE
            name = self.choose(everything, store(), up)
            tried.append(name)
            self.failing(next(s for s in everything if s.NAME == name), up)
        self.assertEqual(tried, ["d", "a", "b", "c"] * 2)

    def test_after_an_outage_no_source_waits_over_15_minutes(self):
        for up in (0, 1, 3, 8, 23):  # its fifth failure: an hour's wait
            self.failing(A, up * MINUTE)
        self.failing(B, 24 * MINUTE)
        self.failing(C, 24 * MINUTE)
        self.assertTrue(self.health.offline())
        self.health.ok(D, 30 * MINUTE)
        self.assertEqual(self.choose((B,), store(), 30 * MINUTE), "b")
        self.assertIsNone(self.choose((A,), store(), 45 * MINUTE - 1))
        self.assertEqual(self.choose((A,), store(), 45 * MINUTE), "a")

    def test_reconnects_in_an_outage_at_most_every_15_minutes(self):
        self.go_offline()
        done = [up for up in range(0, 3600, 300)
                if self.health.remedy(up, True) == "reconnect"]
        self.assertEqual(done, [0, 900, 1800, 2700])

    def test_restarts_after_an_hour_of_failures_with_no_data_left(self):
        self.go_offline(up=100)
        self.assertNotEqual(self.health.remedy(3699, False), "restart")
        self.assertNotEqual(self.health.remedy(3700, True), "restart")
        self.assertEqual(self.health.remedy(3700, False), "restart")

    def test_a_success_or_no_wifi_starts_the_hour_again(self):
        for again in (lambda: self.health.ok(D, 3000),
                      lambda: self.health.start_over()):
            self.setUp()
            self.go_offline(up=0)
            again()
            self.failing(A, 3500)
            self.assertIsNone(self.health.remedy(7099, False))
            self.assertEqual(self.health.remedy(7100, False), "restart")


class ClockTests(unittest.TestCase):
    """The clock is set from the Date header of each reply."""

    def setUp(self):
        self.clock = NOW
        net._doubted = None

    def fetch(self, date):
        """Fetch a reply with that date, an epoch or text."""
        if not isinstance(date, str):
            date = time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime(date))
        test = self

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

        class RTC:
            def __setattr__(self, name, value):
                test.assertEqual(name, "datetime")
                test.clock = calendar.timegm(value)

        source = Source("a")
        source.parse = lambda doc, settings: doc["n"]
        rtc = types.ModuleType("rtc")
        rtc.RTC = RTC
        out = io.StringIO()
        with mock.patch.dict(sys.modules, {"rtc": rtc}), \
                mock.patch.object(net, "_new_connection", Session), \
                mock.patch.object(time, "time", lambda: self.clock), \
                mock.patch.object(time, "localtime", time.gmtime), \
                contextlib.redirect_stdout(out):
            self.assertEqual(net.fetch(source, {}), 1)
        return out.getvalue()

    def test_a_malformed_date_does_not_lose_the_reply(self):
        self.assertIn("ValueError", self.fetch("yesterday-ish"))
        self.assertEqual(self.clock, NOW)

    def test_an_unset_clock_takes_any_date(self):
        self.clock = 946684800
        self.fetch(NOW)
        self.assertEqual(self.clock, NOW)

    def test_a_set_clock_is_corrected_by_up_to_five_minutes(self):
        self.fetch(NOW + 300)
        self.assertEqual(self.clock, NOW + 300)
        self.fetch(NOW)
        self.assertEqual(self.clock, NOW)

    def test_one_server_whose_clock_is_wrong_never_moves_the_clock(self):
        for off in (1200, 7200, -7200, 80000):
            for date in (NOW + off, NOW, NOW + off, NOW):
                self.fetch(date)
                self.assertEqual(self.clock, NOW)

    def test_a_date_far_off_needs_the_next_reply_to_agree(self):
        far = NOW + 400 * 86400
        self.fetch(far)
        self.assertEqual(self.clock, NOW)
        self.clock += 900
        self.fetch(far + 900)
        self.assertEqual(self.clock, far + 900)

    def test_a_good_date_between_two_bad_ones_keeps_the_clock(self):
        far = NOW + 400 * 86400
        for date in (far, NOW, far, NOW - 400 * 86400, far):
            self.fetch(date)
            self.assertEqual(self.clock, NOW)


class HeaderTests(unittest.TestCase):
    """A source may send headers of its own, such as a key."""

    KEY = "not-a-real-key"

    class Keyed(Source):
        def headers(self, settings):
            return {"X-Key": settings["KEY"]}

        def parse(self, doc, settings):
            return doc

    def fetch(self, status=200, error=None, source=None):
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
            def get(self, url, headers, timeout, allow_redirects):
                sent.update(url=url, headers=headers,
                            redirects=allow_redirects)
                if error:
                    raise error("could not send " + key)
                return Response()

        raised = ""
        out = io.StringIO()
        with mock.patch.dict(sys.modules, {"rtc": types.ModuleType("rtc")}), \
                mock.patch.object(net, "_new_connection", Session), \
                contextlib.redirect_stdout(out):
            self.kind = None
            try:
                net.fetch(source or self.Keyed("k"), {"KEY": key})
            except net.FetchError as failure:
                raised = str(failure)
                self.kind = type(failure)
        return sent, raised, out.getvalue()

    def test_headers_are_added_to_the_usual_ones(self):
        sent = self.fetch()[0]
        self.assertEqual(sent["headers"],
                         dict(net._HEADERS, **{"X-Key": self.KEY}))
        self.assertNotIn(self.KEY, sent["url"])
        self.assertNotIn("X-Key", net._HEADERS)

    def test_a_redirect_does_not_take_the_key_elsewhere(self):
        sent, raised, _ = self.fetch(status=302)
        self.assertIs(sent["redirects"], False)
        self.assertEqual(raised, "status 302")
        plain = Source("a")
        plain.parse = lambda doc, settings: doc
        self.assertIs(self.fetch(source=plain)[0]["redirects"], True)

    def test_only_a_429_is_a_rate_limit(self):
        for status, kind in ((429, net.RateLimited), (500, net.FetchError)):
            self.fetch(status)
            self.assertIs(self.kind, kind)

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
