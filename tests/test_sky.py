"""The air, fire and sky screens, and the tables behind them."""

import importlib
import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)
sys.path.append(os.path.join(ROOT, "tools"))
sys.path.append(os.path.join(ROOT, "tests"))

import config
import gfx
import make_tables
import sky
import tables
import timeutil
from fakes import NOW, SETTINGS, fixture_store
from rotation import Rotation
from store import Store
from test_screens import bright_beside_text, drawn, lit, overlaps, strings

NAMES = ("smoke", "wildfire", "sun_moon", "night_sky", "sky_event",
         "best_time")
SCREENS = [importlib.import_module("screens." + name) for name in NAMES]
smoke, wildfire, sun_moon, night_sky, sky_event, best_time = SCREENS

at = timeutil.parse_iso  # times below are UTC; Pacific is 8 hours behind


def empty_store(settings=None):
    """A board with no internet: nothing has ever arrived."""
    return Store(dict(settings or {}), {})


def fire(name="Cedar Creek", acres=1240, held=35, miles=18, bearing="NE"):
    return {"name": name, "acres": acres, "held": held, "miles": miles,
            "bearing": bearing}


def fires_data(fires, capped=False, count=None):
    """What the fires source gives for these fires, nearest first."""
    return {"count": len(fires) if count is None else count,
            "capped": capped, "nearest": fires[:10]}


def bright_around_text(s, screen=None):
    """What makes text hard to read: on a picture, light next to its letters;
    elsewhere, pixels inside a text's box that are neither black, very dim, nor lit
    in the color most of the box is."""
    if hasattr(screen, "pictures"):
        return bright_beside_text(s)
    found = []
    for string, left, top, right, bottom in s.boxes.values():
        inside = {}
        for x in range(left, right):
            for y in range(top, bottom):
                rgb = s.palette[s.bitmap[x, y]]
                if max(rgb >> 16, rgb >> 8 & 255, rgb & 255) > 0x24:
                    inside.setdefault(rgb, []).append((x, y))
        if len(inside) > 1:
            found.append((string, sorted(inside, key=lambda c: len(inside[c]))))
    return found


class HomeTests(unittest.TestCase):
    def test_settings_or_grants_pass(self):
        self.assertEqual(sky.home({"HOME_LAT": "45.5", "HOME_LON": "-122.5"}),
                         (45.5, -122.5))
        for settings in ({}, {"HOME_LAT": "north", "HOME_LON": "-122"}):
            self.assertEqual(sky.home(settings), (42.43, -123.32))


class MoonTests(unittest.TestCase):
    def test_lit_fraction_near_the_quarters(self):
        # JPL Horizons, geocentric, quantity 10, at 00:00 UT.
        for day, lit_percent, waxing in (
                ("2027-08-09", 48.0, True), ("2028-03-04", 46.1, True),
                ("2028-02-04", 52.2, True), ("2028-09-26", 54.7, True),
                ("2027-08-26", 40.2, False), ("2028-01-19", 48.1, False),
                ("2028-05-16", 54.4, False)):
            percent, grows = timeutil.moon(at(day + "T00:00"))
            self.assertLessEqual(abs(percent - lit_percent), 3, day)
            self.assertEqual(grows, waxing, day)


class EventTableTests(unittest.TestCase):
    def test_in_date_order_from_this_month(self):
        dates = [event[:3] for event in tables.SKY_EVENTS]
        self.assertEqual(dates, sorted(dates))
        self.assertEqual(dates[0], (2026, 12, 13))

    def test_2028_showers_are_derived_from_the_2027_peaks(self):
        showers = [event for event in tables.SKY_EVENTS
                   if event[0] == 2028 and "ECLIPSE" not in event[3]]
        self.assertEqual(showers, [
            (2028, 1, 3, "QUADRANTIDS"), (2028, 4, 21, "LYRIDS"),
            (2028, 5, 4, "ETA AQUARIIDS"), (2028, 8, 11, "PERSEIDS"),
            (2028, 10, 20, "ORIONIDS"), (2028, 12, 13, "GEMINIDS")])
        with open(os.path.join(ROOT, "tables.py")) as f:
            lines = f.read().split("\n")
        marked = [line for line in lines if line.endswith("# derived")]
        self.assertEqual(len(marked), 6)

    def test_a_night_runs_from_noon_to_noon(self):
        for peak, night in (("2027-04-22T19:00", (2027, 4, 22)),
                            ("2027-04-22T18:59", (2027, 4, 21)),
                            ("2027-04-23T18:00", (2027, 4, 22))):
            self.assertEqual(make_tables.night_of(at(peak)), night, peak)

    def test_only_eclipses_seen_from_southern_oregon(self):
        eclipses = [event for event in tables.SKY_EVENTS
                    if "ECLIPSE" in event[3]]
        self.assertEqual(eclipses, [
            (2028, 1, 11, "PARTIAL LUNAR ECLIPSE"),
            (2028, 12, 31, "PARTIAL LUNAR ECLIPSE")])

    def test_tables_py_is_up_to_date(self):
        with open(os.path.join(ROOT, "tables.py")) as f:
            self.assertEqual(f.read(), make_tables.render())


class PlanetTableTests(unittest.TestCase):
    def test_every_month_through_2028(self):
        months = [(2026, 12)] + [(y, m) for y in (2027, 2028)
                                 for m in range(1, 13)]
        self.assertEqual(sorted(tables.PLANETS), months)

    def test_each_line_fits_the_panel(self):
        surface = drawn(sky_event, empty_store())
        for month, text in tables.PLANETS.items():
            lines = text.split("\n")
            self.assertLessEqual(len(lines), 2, month)
            for line in lines:
                self.assertLessEqual(surface.width(line, 0), 122, line)

    def test_up_means_ten_degrees_high_in_a_dark_sky(self):
        start = at("2027-01-15T08:00")  # local midnight

        # One sample in the morning and one in the evening.
        def names(sun_am, planet_am, sun_pm, planet_pm):
            return make_tables.planet_text({
                "sun": [(start + 3600, sun_am), (start + 72000, sun_pm)],
                "venus": [(start + 3600, planet_am),
                          (start + 72000, planet_pm)]})

        self.assertEqual(names(-6, 10, -30, 9.9), "AM VENUS")
        self.assertEqual(names(-5.9, 40, -30, 40), "PM VENUS")
        self.assertEqual(names(-30, 40, -30, 40), "PM VENUS\nAM VENUS")
        self.assertEqual(names(-30, 0, -30, 0), "NO PLANETS UP")


class SkyEventTests(unittest.TestCase):
    def test_counts_down_to_the_quadrantids(self):
        self.assertEqual(sky_event.next_event(NOW),
                         (12, 2027, 1, 3, "QUADRANTIDS"))
        self.assertEqual(
            strings(drawn(sky_event, fixture_store())),
            ["QUADRANTIDS", "12", "DAYS", "PEAK JAN 3", "DARK MOON"])

    def test_a_shower_stays_tonight_until_morning(self):
        for now, days in (("2027-01-03T12:00", 1), ("2027-01-03T20:00", 0),
                          ("2027-01-04T13:00", 0)):  # 5 AM
            self.assertEqual(sky_event.next_event(at(now))[0], days, now)
        self.assertEqual(sky_event.next_event(at("2027-01-04T15:00"))[4],
                         "LYRIDS")  # 7 AM
        self.assertIn("TONIGHT", strings(drawn(sky_event, empty_store(),
                                               at("2027-01-03T20:00"))))

    def test_one_day_and_eclipse_day(self):
        self.assertIn("DAY", strings(drawn(sky_event, empty_store(),
                                           at("2027-01-02T20:00"))))
        texts = strings(drawn(sky_event, empty_store(),
                              at("2028-12-31T16:00")))
        self.assertEqual(texts, ["PARTIAL LUNAR ECLIPSE", "TODAY",
                                 "ON DEC 31"])

    def test_skipped_once_no_event_is_left(self):
        now = at("2029-01-01T20:00")
        self.assertIsNone(sky_event.next_event(now))
        self.assertFalse(sky_event.ready(empty_store(), now))
        self.assertTrue(sky_event.ready(empty_store(), NOW))
        for when, expected in ((now, {"sun_moon"}),
                               (NOW, {"sun_moon", "sky_event"})):
            rotation = Rotation(config, (sky_event, sun_moon))
            shown = {rotation.next(empty_store(), when).NAME
                     for _ in range(8)}
            self.assertEqual(shown, expected)

    def test_meteors_only_for_showers(self):
        store = empty_store()
        for now, moves in ((NOW, True), (at("2028-01-05T20:00"), False)):
            s = drawn(sky_event, store, now)
            first = lit(s)
            changed = False
            for i in range(60):
                sky_event.tick(s, store, now, i * 0.1)
                self.assertEqual(bright_around_text(s, sky_event), [], i)
                changed = changed or lit(s) != first
            self.assertEqual(changed, moves)


class SunMoonTests(unittest.TestCase):
    def test_times_day_length_and_moon(self):
        texts = strings(drawn(sun_moon, empty_store()))
        self.assertEqual(texts[:3], ["9H 04M", "7:39", "4:43"])
        percent, waxing = timeutil.moon(NOW)
        self.assertEqual(texts[3:], ["%d%% WAXING" % percent])
        self.assertEqual([sun_moon._phase(*moon) for moon in
                          ((100, True), (99, False), (50, False), (0, True))],
                         ["FULL MOON", "FULL MOON", "50% WANING", "NEW MOON"])

    def test_the_shadow_covers_the_unlit_side(self):
        def lit_columns(percent, waxing):
            s = drawn(sun_moon, empty_store())
            sun_moon.pictures.show(s, "sun_moon")
            sun_moon._shadow(s, percent, waxing)
            shade = s._slot(sun_moon._UNLIT)
            return [s.bitmap[x, 19] != shade for x in range(99, 119)]

        self.assertTrue(all(lit_columns(100, True)))
        self.assertFalse(any(lit_columns(0, True)))
        self.assertEqual(lit_columns(50, True), [False] * 10 + [True] * 10)
        self.assertEqual(lit_columns(50, False), [True] * 10 + [False] * 10)

    def test_the_sun_is_up_only_in_the_day(self):
        store = empty_store()

        def sun(now):
            """The left of its core, or None."""
            s = drawn(sun_moon, store, now)
            core = sun_moon._CORE & 0xFFFFFF
            return min((x for x in range(128) for y in range(50)
                        if s._colors[s.bitmap[x, y]] == core), default=None)

        self.assertIsNone(sun(NOW))  # 5 PM
        xs = [sun(at(now)) for now in ("2026-12-22T17:00", "2026-12-22T23:00")]
        self.assertLess(xs[0], 30)
        self.assertGreater(xs[1], 50)


class VisibleTests(unittest.TestCase):
    def setUp(self):
        self.rise, self.set = sky.sun_times(SETTINGS, NOW)

    def one(self, start, elevation=60, minutes=6):
        return night_sky.visible([(start, minutes, elevation)], self.rise,
                                 self.set)

    def test_only_in_a_dark_sky_with_the_station_still_lit(self):
        self.assertEqual(self.one(at("2026-12-23T10:52")), [])  # 2:52 AM
        self.assertEqual(len(self.one(self.set + 40 * 60 - 180)), 1)
        for offset, seen in ((19, 0), (20, 1), (150, 1), (151, 0)):
            # The highest point is half way through the six minutes.
            self.assertEqual(len(self.one(self.set + offset * 60 - 180)),
                             seen, offset)
            # The same before the next sunrise, a day on.
            rise = self.rise + timeutil.DAY
            self.assertEqual(len(self.one(rise - offset * 60 - 180)), seen,
                             -offset)

    def test_low_passes_are_left_out(self):
        start = self.set + 3600
        self.assertEqual(self.one(start, elevation=19), [])
        self.assertEqual(len(self.one(start, elevation=20)), 1)


class NightSkyTests(unittest.TestCase):
    def store(self, passes, cloud=0):
        store = fixture_store()
        store.put("passes", passes, NOW)
        start = NOW - NOW % 3600
        store.get("home")["hours"] = [
            (start + i * 3600, 40, 0, 0, 0, cloud) for i in range(24)]
        return store

    def test_fixture_pass_and_planets(self):
        texts = strings(drawn(night_sky, fixture_store()))
        # Not today's, so the day is named.
        self.assertEqual(texts[:2], ["STATION PASS", "THU 6:56 AM"])
        for line in tables.PLANETS[2026, 12].split("\n"):
            self.assertIn(line, texts)

    def test_tonights_pass_and_the_sky_at_that_hour(self):
        sets = sky.sun_times(SETTINGS, NOW)[1]
        for cloud, word in ((0, "CLEAR"), (50, "PARTLY"), (90, "CLOUDY")):
            store = self.store([(sets + 3600, 6, 40)], cloud)
            texts = strings(drawn(night_sky, store))
            self.assertEqual(texts[:4],
                             ["STATION PASS", "5:43 PM", "6 MIN", word])

    def test_cloud_for_a_pass_more_than_twelve_hours_off(self):
        store = self.store([(at("2026-12-23T14:45"), 6, 40)], 90)  # 6:45 AM
        self.assertIn("CLOUDY", strings(drawn(night_sky, store)))

    def test_no_cloud_word_from_an_old_forecast(self):
        store = self.store([(NOW + 3600, 6, 40)], 90)
        store.put("home", store.get("home"), NOW - 13 * 3600)
        self.assertNotIn("CLOUDY", strings(drawn(night_sky, store)))

    def test_a_pass_that_is_over_is_not_shown(self):
        sets = sky.sun_times(SETTINGS, NOW)[1]
        store = self.store([(sets + 3600, 6, 40)])
        during = strings(drawn(night_sky, store, sets + 3600 + 120))
        self.assertIn("5:43 PM", during)
        after = strings(drawn(night_sky, store, sets + 3600 + 6 * 60))
        self.assertIn("NO VISIBLE PASS", after)

    def test_without_internet_still_shows_the_planets(self):
        texts = strings(drawn(night_sky, empty_store()))
        self.assertEqual(
            texts, ["NO PASS DATA"] + tables.PLANETS[2026, 12].split("\n"))

    def test_no_planet_line_in_a_month_not_in_the_table(self):
        texts = strings(drawn(night_sky, empty_store(),
                              at("2029-03-10T20:00")))
        self.assertEqual(texts, ["NO PASS DATA"])

    def test_the_station_flies_only_when_there_is_a_pass(self):
        for store, moves in ((fixture_store(), True), (empty_store(), False)):
            s = drawn(night_sky, store)
            night_sky.tick(s, store, NOW, 1.0)
            first = lit(s)
            night_sky.tick(s, store, NOW, 3.0)
            self.assertEqual(lit(s) != first, moves)


class SmokeTests(unittest.TestCase):
    def drawn(self, aqi):
        store = fixture_store()
        store.put("air", {"aqi": aqi}, NOW)
        return drawn(smoke, store)

    def test_words_at_each_edge(self):
        for aqi, word in ((0, "GOOD"), (42, "GOOD"), (50, "GOOD"),
                          (51, "MODERATE"), (100, "MODERATE"),
                          (101, "UNHEALTHY FOR SOME"),
                          (150, "UNHEALTHY FOR SOME"), (151, "UNHEALTHY"),
                          (201, "VERY UNHEALTHY"), (301, "HAZARDOUS"),
                          (500, "HAZARDOUS")):
            self.assertEqual(strings(self.drawn(aqi)),
                             ["AIR QUALITY", str(aqi), word])

    def test_the_first_alert_value_changes_color(self):
        self.assertEqual(config.SMOKE_AQI, 100)
        self.assertNotEqual(smoke.category(100)[1], smoke.category(101)[1])

    def test_the_view_closes_in_as_the_index_rises(self):
        views = []
        for aqi in (42, 80, 130, 175, 250, 900):
            self.drawn(aqi)
            views.append(smoke._view)
        self.assertEqual(views, [0, 1, 2, 3, 3, 3])

    def test_haze_drifts_only_when_there_is_some(self):
        for aqi, moves in ((42, False), (80, True), (175, True)):
            s = self.drawn(aqi)
            first = lit(s)
            smoke.tick(s, None, NOW, 2.0)
            self.assertEqual(lit(s) != first, moves, aqi)


class WildfireTests(unittest.TestCase):
    def texts(self, fires, **more):
        store = fixture_store()
        store.put("fires", fires_data(fires, **more), NOW)
        return strings(drawn(wildfire, store))

    def test_the_two_nearest(self):
        fires = [fire(), fire("SHASTA", 60, None, 24, "SW"), fire("THIRD")]
        self.assertEqual(self.texts(fires), [
            "3 FIRES", "18 MI NE", "CEDAR CREEK", "1,240 ACRES", "35% HELD",
            "24 MI SW", "SHASTA", "60 ACRES"])

    def test_one_fire_and_missing_figures(self):
        self.assertEqual(self.texts([fire(acres=None, held=None)]), [
            "1 FIRE", "18 MI NE", "CEDAR CREEK", "SIZE --", "HELD --"])

    def test_a_count_the_server_cut_short_says_so(self):
        self.assertEqual(
            self.texts([fire()], capped=True, count=100)[0], "100+ FIRES")
        self.assertEqual(self.texts([fire()], count=37)[0], "37 FIRES")

    def test_the_rings_are_closed(self):
        store = fixture_store()
        store.put("fires", fires_data([fire(miles=1)]), NOW)
        s = drawn(wildfire, store)
        for ring in (10, 20, 30):
            for degrees in range(0, 360):
                angle = math.radians(degrees)
                x = math.floor(31 + ring * math.cos(angle) + 0.5)
                y = math.floor(32 + ring * math.sin(angle) + 0.5)
                self.assertTrue(
                    any(s.bitmap[x + dx, y + dy]
                        for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                        if 0 <= x + dx < 128 and 0 <= y + dy < 64),
                    (ring, degrees))
            # The last step of the circle, where the gap was.
            x = math.floor(31 + ring * math.cos(-0.1) + 0.5)
            y = math.floor(32 + ring * math.sin(-0.1) + 0.5)
            self.assertTrue(s.bitmap[x, y], ring)

    def test_the_nearest_fire_flickers(self):
        store = fixture_store()
        store.put("fires", fires_data(
            [fire(miles=40), fire(miles=60, bearing="SW")]), NOW)
        s = drawn(wildfire, store)
        hot = gfx.snap(gfx.HOT)

        def dots():
            return {k for k, c in lit(s).items() if c == hot and k[0] < 62}

        sizes = []
        for t in (0.0, 0.4, 0.7, 1.1):  # it changes three times a second
            wildfire.tick(s, store, NOW, t)
            sizes.append(len(dots()))
        self.assertEqual(sizes[0], sizes[2])
        self.assertEqual(sizes[1], sizes[3])
        self.assertTrue(0 < sizes[1] - sizes[0] <= 20, sizes)

    def test_a_long_name_is_cut_to_fit(self):
        texts = self.texts([fire("East Fork Of The Illinois River Complex")])
        self.assertEqual(texts[2], "EAST FORK OF TH")

    def test_no_fires(self):
        self.assertEqual(self.texts([]), ["NO FIRES NEARBY"])

    def test_the_sweep_leaves_the_picture_showing(self):
        store = fixture_store()
        store.put("fires", fires_data([fire()]), NOW)
        sweep = [gfx.snap(rgb) for rgb in (0x006D49, 0x004924, 0x002424)]
        s = drawn(wildfire, store)

        def picture():
            # All but the sweep and the flickering dot, 18 miles northeast.
            return {(x, y): c for (x, y), c in lit(s).items()
                    if c not in sweep and max(abs(x - 36), abs(y - 27)) > 3}

        still = picture()
        swept = set()
        for i in range(120):
            wildfire.tick(s, store, NOW, i * 0.1)
            self.assertEqual(picture(), still)
            swept.add(tuple(sorted(lit(s))))
        self.assertGreater(len(swept), 50)


class BestTimeTests(unittest.TestCase):
    def test_the_best_two_hours_of_today(self):
        now = at("2026-12-22T16:00")  # 8 AM
        store = hourly_store(now, temp=lambda h: 52 if h in (13, 14) else 35)
        texts = strings(drawn(best_time, store, now))
        self.assertEqual(texts[:5], ["BEST TODAY", "1-3 PM", "52°", "5 MPH",
                                     "AQI 42"])

    def test_tomorrow_once_fewer_than_two_hours_are_left(self):
        for now, title in (("2026-12-22T23:30", "BEST TODAY"),  # 3:30 PM
                           ("2026-12-23T00:30", "BEST TOMORROW")):
            texts = strings(drawn(best_time, hourly_store(at(now)), at(now)))
            self.assertEqual(texts[0], title)

    def test_hours_are_matched_by_time_not_position(self):
        arrived = at("2026-12-22T13:00")
        store = hourly_store(arrived,
                             temp=lambda h: {9: 52, 10: 52, 13: 46,
                                            14: 46}.get(h, 40))
        now = arrived + 7 * 3600  # noon: the warm morning is past
        texts = strings(drawn(best_time, store, now))
        self.assertEqual(texts[:2], ["BEST TODAY", "1-3 PM"])

    def test_the_current_hour_counts_with_half_an_hour_left(self):
        warm = lambda h: 52 if h in (13, 14) else 40
        for now, window in (("2026-12-22T21:30", "1-3 PM"),  # 1:30 PM
                            ("2026-12-22T21:31", "2-4 PM")):
            store = hourly_store(at(now), temp=warm)
            self.assertEqual(strings(drawn(best_time, store, at(now)))[1],
                             window, now)

    def test_tomorrow_is_not_judged_by_todays_air(self):
        now = at("2026-12-23T00:30")
        store = hourly_store(now, aqi=500)
        texts = strings(drawn(best_time, store, now))
        self.assertEqual(texts[0], "BEST TOMORROW")
        self.assertNotIn("AQI 500", texts)

    def test_poor_all_day(self):
        now = at("2026-12-22T16:00")
        store = hourly_store(now, temp=lambda h: 20, rain=0.1, wind=30)
        texts = strings(drawn(best_time, store, now))
        self.assertEqual(texts[:2], ["TODAY", "POOR"])

    def test_no_air_quality_and_no_hours(self):
        now = at("2026-12-22T16:00")
        texts = strings(drawn(best_time, hourly_store(now, aqi=None), now))
        self.assertFalse([t for t in texts if t.startswith("AQI")])
        store = fixture_store()
        store.get("home")["hours"] = []
        self.assertEqual(strings(drawn(best_time, store)),
                         ["BEST TIME", "NO FORECAST"])


def hourly_store(now, temp=lambda hour: 60, rain=0, wind=5, aqi=42):
    """24 forecast hours from now; aqi None leaves air quality out."""
    fixtures = fixture_store()
    store = empty_store(SETTINGS)
    start = now - now % 3600
    home = dict(fixtures.get("home"), hours=[
        (start + i * 3600, temp(timeutil.local(start + i * 3600)[3]), 0,
         rain, wind, 0) for i in range(24)])
    store.put("home", home, now)
    if aqi is not None:
        store.put("air", {"aqi": aqi}, now)
    return store


class ExtremeTests(unittest.TestCase):
    def assert_fits(self, s, screen):
        boxes = list(s.boxes.values())
        for i, a in enumerate(boxes):
            self.assertGreaterEqual(a[1], 0, a)
            self.assertGreaterEqual(a[2], 0, a)
            self.assertLessEqual(a[3], 128, a)
            self.assertLessEqual(a[4], 64, a)
            for b in boxes[i + 1:]:
                self.assertFalse(overlaps(a, b), (a, b))
        # Text stands out from what is behind it.
        self.assertEqual(bright_around_text(s, screen), [])

    def test_air_and_fires(self):
        store = fixture_store()
        for aqi in (0, 100, 150, 250, 500):
            store.put("air", {"aqi": aqi}, NOW)
            self.assert_fits(drawn(smoke, store), smoke)
        for count, capped in ((0, False), (1, False), (2, False),
                              (99, False), (100, True)):
            found = [fire("W" * 50, 999999, 100, 75, "NW")] * count
            store.put("fires", fires_data(found, capped, count), NOW)
            self.assert_fits(drawn(wildfire, store), wildfire)

    def test_sun_and_events_through_two_years(self):
        store = empty_store()
        far = empty_store({"HOME_LAT": "60", "HOME_LON": "-123"})
        for day in range(0, 740):
            now = NOW + day * timeutil.DAY
            if sky_event.next_event(now):
                self.assert_fits(drawn(sky_event, store, now), sky_event)
            if day % 7 == 0:
                for settings in (store, far):
                    self.assert_fits(drawn(sun_moon, settings, now), sun_moon)

    def test_night_sky(self):
        rise, sets = sky.sun_times(SETTINGS, NOW)
        for start, minutes in ((sets + 3600, 99), (rise - 3600, 11),
                               (rise + timeutil.DAY - 3600, 11)):
            store = fixture_store()
            store.put("passes", [(start, minutes, 90)], NOW)
            self.assert_fits(drawn(night_sky, store), night_sky)
        for month in range(25):
            self.assert_fits(drawn(night_sky, empty_store(),
                                   NOW + month * 30 * timeutil.DAY), night_sky)

    def test_best_time(self):
        for temp, wind, aqi, rain in ((104, 100, 500, 1), (-8, 100, 500, 0),
                                      (60, 0, 0, 0)):
            for day in ("2026-12-22", "2027-06-21"):
                for hour in range(24):
                    now = at(day + "T%02d:00" % hour)
                    store = hourly_store(now, lambda h: temp, rain, wind, aqi)
                    self.assert_fits(drawn(best_time, store, now), best_time)


class SettingsTests(unittest.TestCase):
    def test_needs_uses_and_motion(self):
        self.assertEqual(
            [(s.NEEDS, getattr(s, "USES", ()), getattr(s, "STILL", False))
             for s in SCREENS],
            [(("air",), (), True), (("fires",), (), False), ((), (), True),
             ((), ("passes", "home"), False), ((), (), False),
             (("home",), ("air",), True)])


if __name__ == "__main__":
    unittest.main()
