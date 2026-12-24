"""The three alerts: when they fire, when they take the panel and how they look."""

import contextlib
import io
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
import timeutil
from fakes import fixture_store
from rotation import Rotation
from screens import (aurora, best_time, clock, down_the_rogue, five_day,
                     freezing_level, mountains, next_24, night_sky,
                     powder_alert, ride_saturday, right_now, river_alert,
                     river_now, river_outlook, sky_event, smoke, smoke_alert,
                     snow_report, snowpack, sun_moon, wildfire)
from test_app import Rig
from test_screens import bright_beside_text, drawn, lit, overlaps, strings
from test_sky import bright_around_text

DEC = timeutil.parse_iso("2026-12-22T20:00")  # 12 noon Pacific
MIDNIGHT = timeutil.parse_iso("2026-12-23T08:00")  # the next, Pacific
JAN = timeutil.parse_iso("2027-01-15T20:00")
AUG = timeutil.parse_iso("2027-08-15T19:00")

ALERTS = (smoke_alert, river_alert, powder_alert)
ROTATING = (clock, right_now, river_now, river_outlook, down_the_rogue,
            snow_report, mountains, five_day, next_24, ride_saturday,
            freezing_level, snowpack, best_time, smoke, wildfire, sun_moon,
            night_sky, sky_event)
HOUR = 3600


def store(now=DEC, aqi=42, snow=None, cfs=1500, ft=2.0, forecast=()):
    """The fixtures with what the alerts look at replaced; quiet by default.

    forecast is [(hours ahead, ft, cfs)].
    """
    s = fixture_store(now)
    inches = dict.fromkeys(config.MOUNTAIN_KEYS, 0.0)
    inches.update(snow or {})
    s.put("recent_snow", {key: (amount, None)
                          for key, amount in inches.items()}, now)
    s.put("air", {"aqi": aqi}, now)
    river = s.get("river")
    river[config.GRANTS_PASS].update(cfs=cfs, ft=ft, at=now)
    s.put("river", river, now)
    s.put("river_forecast",
          [(now + int(h * HOUR), stage, flow) for h, stage, flow in forecast],
          now)
    return s


def loud(now=DEC):
    """All three alerts' conditions."""
    return store(now, aqi=152, snow={"diamond": 12.0}, ft=19.2)


def refresh(s, now):
    for name in ("recent_snow", "air", "river", "river_forecast"):
        if name == "river":
            s.get(name)[config.GRANTS_PASS]["at"] = now
        s.put(name, s.get(name), now)


def errors(out):
    """What was printed, the status lines aside."""
    return [line for line in out.splitlines()
            if not line.startswith("status ")]


def rotation(screens=ROTATING + ALERTS + (aurora,)):
    return Rotation(config, screens)


def turn(r, s, now):
    """What the app would put up at a change of screen."""
    return r.alert(s, now) or r.next(s, now)


def run(r, s, start, seconds):
    """[(seconds in, name)] of the screens shown, the data kept fresh."""
    now, shown = start, []
    while now < start + seconds:
        refresh(s, now)
        screen = turn(r, s, now)
        shown.append((now - start, screen.NAME))
        now += getattr(screen, "SECONDS", config.SCREEN_SECONDS)
    return shown


def names(shown):
    return [name for _, name in shown]


class ThresholdTests(unittest.TestCase):
    def test_powder_never_draws_a_mountain_left_below_the_threshold(self):
        powder_alert.choose("ashland")
        s = store(snow={"ashland": 3.0, "diamond": 12.0})
        self.assertIn("DIAMOND LAKE", strings(drawn(powder_alert, s, DEC)))

    def test_powder_from_ten_inches(self):
        self.assertFalse(powder_alert.subjects(
            store(snow={"diamond": 9.9}), DEC))
        for amount in (10.0, 9.99999):  # a sum in the board's precision
            self.assertEqual(powder_alert.subjects(
                store(snow={"diamond": amount}), DEC), ("diamond",), amount)

    def test_powder_lists_the_most_snow_first(self):
        s = store(snow={"ashland": 11.0, "bachelor": 14.0, "diamond": 9.0})
        self.assertEqual(powder_alert.subjects(s, DEC),
                         ("bachelor", "ashland"))

    def test_smoke_above_100(self):
        self.assertFalse(smoke_alert.subjects(store(aqi=100), DEC))
        self.assertTrue(smoke_alert.subjects(store(aqi=101), DEC))

    def river(self, **values):
        return bool(river_alert.subjects(store(**values), DEC))

    def test_river_doubling_within_48_hours(self):
        self.assertTrue(self.river(cfs=2000, forecast=[(24, 5, 4000)]))
        self.assertTrue(self.river(cfs=2000, forecast=[(48, 5, 4000)]))
        self.assertFalse(self.river(cfs=2000, forecast=[(24, 5, 3999)]))
        self.assertFalse(self.river(cfs=2000, forecast=[(49, 5, 4000)]))
        self.assertFalse(self.river(cfs=2000, forecast=[(-1, 5, 4000)]))

    def test_river_doubling_of_a_small_flow_is_quiet(self):
        self.assertFalse(self.river(cfs=1000, forecast=[(24, 4, 2999)]))
        self.assertTrue(self.river(cfs=1000, forecast=[(24, 4, 3000)]))

    def test_river_at_18_feet_now_or_in_the_forecast(self):
        self.assertTrue(self.river(ft=18.0))
        self.assertFalse(self.river(ft=17.99))
        self.assertTrue(self.river(forecast=[(100, 18.0, 1600)]))
        self.assertFalse(self.river(forecast=[(-1, 18.0, 1600)]))

    def test_river_stage_counts_only_within_six_days(self):
        # The alert names a weekday, which further ahead would be ambiguous.
        self.assertTrue(self.river(forecast=[(144, 18.0, 1600)]))
        self.assertFalse(self.river(forecast=[(145, 18.0, 1600)]))

    def test_river_crest_named_is_the_highest_within_six_days(self):
        s = store(forecast=[(24, 18.5, None), (200, 30.0, None)])
        self.assertIn("18.5", strings(drawn(river_alert, s)))

    def test_river_forecast_points_with_only_a_stage_or_only_a_flow(self):
        self.assertTrue(self.river(forecast=[(24, 18.0, None)]))
        self.assertTrue(self.river(forecast=[(24, None, 3000)]))
        self.assertFalse(self.river(
            forecast=[(24, None, 2000), (30, 5.0, None)]))

    def test_river_without_a_current_reading_has_only_the_stage_rule(self):
        self.assertFalse(self.river(cfs=None, ft=None,
                                    forecast=[(24, 9, 90000)]))
        self.assertTrue(self.river(cfs=None, ft=None,
                                   forecast=[(24, 19, 90000)]))

    def test_expired_data_never_fires(self):
        s = loud(DEC - config.EXPIRE_SECONDS - 1)
        for screen in ALERTS:
            self.assertFalse(screen.subjects(s, DEC), screen.NAME)
        r = rotation()
        self.assertIsNone(r.alert(s, DEC))


class TurnTests(unittest.TestCase):
    def test_in_order_with_a_screen_between_and_each_every_five_minutes(self):
        shown = run(rotation(), loud(), DEC, 900)
        self.assertEqual(names(shown)[:6:2],
                         ["smoke_alert", "river_alert", "powder_alert"])
        for screen in ALERTS:
            times = [at for at, name in shown if name == screen.NAME]
            self.assertEqual(len(times), 3, screen.NAME)
            for a, b in zip(times, times[1:]):
                self.assertTrue(300 <= b - a < 330, times)
        alerted = [name.endswith("_alert") for name in names(shown)]
        self.assertNotIn((True, True), zip(alerted, alerted[1:]))

    def test_one_alert_is_not_shown_again_for_five_minutes(self):
        r, s = rotation(), store(aqi=200)
        self.assertEqual(turn(r, s, DEC).NAME, "smoke_alert")
        for later in (30, 299):
            turn(r, s, DEC + later)
            self.assertIsNone(r.alert(s, DEC + later))
        self.assertIs(r.alert(s, DEC + 300), smoke_alert)

    def test_an_alert_shown_while_the_clock_was_wrong_can_come_again(self):
        r = rotation()
        year = 365 * 86400  # so that it is the same season
        self.assertIs(r.alert(loud(DEC + year), DEC + year), smoke_alert)
        r.next(loud(), DEC)
        self.assertIs(r.alert(loud(), DEC), smoke_alert)

    def test_up_after_a_stand_in_aurora_silences_and_goes_on(self):
        r, s = rotation(ALERTS + (aurora,)), loud()
        r.next(s, DEC)  # nothing else to show
        self.assertIs(r.alert(s, DEC), smoke_alert)
        r.press_up(DEC)
        self.assertIsNone(r.alert(s, DEC))
        self.assertEqual(r.next(s, DEC).NAME, "aurora")
        self.assertFalse(r.aurora_on)
        self.assertIs(r.alert(s, DEC), river_alert)
        r.next(s, DEC + 400)
        self.assertIsNot(r.alert(s, DEC + 400), smoke_alert)

    def test_an_alert_that_cannot_tell_is_no_alert(self):
        r, s = rotation(), loud()
        with mock.patch.object(smoke_alert, "subjects",
                               side_effect=KeyError("secret")):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertIs(r.alert(s, DEC), river_alert)
        self.assertEqual(out.getvalue(), "error: KeyError on smoke_alert\n")

    def test_powder_only_in_the_snow_months(self):
        s = store(AUG, snow={"diamond": 40.0})
        self.assertIsNone(rotation().alert(s, AUG))

    def test_up_silences_that_alert_until_local_midnight(self):
        r, s = rotation(), loud()
        self.assertIs(turn(r, s, DEC), smoke_alert)
        r.press_up(DEC)
        shown = names(run(r, s, DEC, 1200))
        self.assertFalse(shown[0].endswith("_alert"))
        self.assertNotIn("smoke_alert", shown)
        self.assertIn("river_alert", shown)
        self.assertIn("powder_alert", shown)
        late, after = loud(MIDNIGHT - 60), loud(MIDNIGHT)
        self.assertNotIn("smoke_alert",
                         names(run(r, late, MIDNIGHT - 60, 60)))
        self.assertIn("smoke_alert", names(run(r, after, MIDNIGHT, 60)))

    def test_up_on_powder_leaves_only_a_new_mountain_to_show(self):
        r = rotation()
        both = store(snow={"diamond": 14.0, "bachelor": 12.0})
        self.assertIs(turn(r, both, DEC), powder_alert)
        r.press_up(DEC)
        turn(r, both, DEC + 1)
        self.assertIsNone(r.alert(both, DEC + HOUR))
        third = store(DEC + HOUR, snow={"diamond": 20.0, "bachelor": 12.0,
                                        "ashland": 10.0})
        self.assertIs(r.alert(third, DEC + HOUR), powder_alert)
        self.assertIn("MT ASHLAND",
                      strings(drawn(powder_alert, third, DEC + HOUR)))

    def test_up_on_an_ordinary_screen_silences_nothing(self):
        r, s = rotation(), loud()
        turn(r, s, DEC)
        turn(r, s, DEC + 20)
        r.press_up(DEC + 21)
        self.assertIs(turn(r, s, DEC + 400), smoke_alert)

    def test_down_during_an_alert_and_again_goes_to_the_next_screen(self):
        r, s = rotation(), loud()
        r.next(s, DEC)  # right_now
        self.assertIs(turn(r, s, DEC), smoke_alert)
        r.press_down(DEC)
        self.assertEqual(turn(r, s, DEC).NAME, "aurora")
        r.press_down(DEC)
        self.assertEqual(turn(r, s, DEC).NAME, "snow_report")
        self.assertFalse(r.resumed)

    def test_down_off_returns_to_the_interrupted_screen_before_any_alert(self):
        r, s = rotation(), store()
        first = turn(r, s, DEC).NAME
        r.press_down(DEC)
        turn(r, s, DEC)
        r.press_down(DEC)
        s = loud()
        self.assertEqual(turn(r, s, DEC).NAME, first)
        self.assertIs(turn(r, s, DEC), smoke_alert)

    def test_none_while_the_user_has_aurora_on(self):
        r, s = rotation(), loud()
        r.press_down(DEC)
        self.assertIsNone(r.alert(s, DEC))

    def test_over_a_stand_in_aurora_and_down_then_works(self):
        r, s = rotation(ALERTS + (aurora,)), loud()
        self.assertEqual(r.next(s, DEC).NAME, "aurora")
        self.assertIs(r.alert(s, DEC), smoke_alert)
        r.press_down(DEC)
        self.assertTrue(r.aurora_on)

    def test_their_data_is_fetched_when_no_screen_in_season_needs_it(self):
        r = rotation(ALERTS + (aurora,))
        self.assertEqual(r.wanted(AUG), {"air", "river", "river_forecast"})
        self.assertEqual(r.wanted(JAN),
                         {"air", "river", "river_forecast", "recent_snow"})


class TwoHourTests(unittest.TestCase):
    def check(self, start, data, active):
        r = rotation()
        seen = set(names(run(r, data, start, 2 * HOUR)))
        month = timeutil.local(start)[1]
        expected = {screen.NAME for screen in ROTATING
                    if r._in_season(screen.NAME, month)}
        self.assertEqual(seen, expected | set(active))

    def test_january(self):
        self.check(JAN, store(JAN), ())
        self.check(JAN, loud(JAN),
                   ("smoke_alert", "river_alert", "powder_alert"))

    def test_august(self):
        self.check(AUG, store(AUG), ())
        self.check(AUG, loud(AUG), ("smoke_alert", "river_alert"))


class AppTests(unittest.TestCase):
    def rig(self):
        rig = Rig(screens=(clock, right_now, smoke_alert, aurora),
                  sources=())
        rig.network.up = False
        rig.device.set_epoch(DEC)
        rig.store = rig.app.store = store(DEC)
        return rig

    def test_comes_at_a_change_of_screen_and_stays_20_seconds(self):
        rig = self.rig()
        rig.start()
        first = rig.screen
        rig.run(2)
        rig.store.put("air", {"aqi": 180}, DEC)
        rig.run(7)
        self.assertEqual(rig.screen, first)
        rig.run(2)
        self.assertEqual(rig.screen, "smoke_alert")
        rig.run(18)
        self.assertEqual(rig.screen, "smoke_alert")
        rig.run(2)
        self.assertIn(rig.screen, ("clock", "right_now"))

    def test_a_failed_draw_is_a_strike_and_a_normal_screen_shows(self):
        rig = self.rig()
        rig.store.put("air", {"aqi": 180}, DEC)
        with mock.patch.object(smoke_alert, "draw",
                               side_effect=KeyError("secret")):
            out = rig.start()
        self.assertEqual(errors(out), ["error: KeyError on smoke_alert"])
        self.assertIn(rig.screen, ("clock", "right_now"))
        self.assertEqual(rig.app._strikes["smoke_alert"][0], 1)

    def test_failing_subjects_are_struck_and_then_left_alone(self):
        rig = self.rig()
        with mock.patch.object(smoke_alert, "subjects",
                               side_effect=KeyError("secret")) as subjects:
            out = rig.start() + rig.run(600)
        self.assertEqual(subjects.call_count, config.SCREEN_STRIKES)
        self.assertEqual(errors(out), ["error: KeyError on smoke_alert"]
                         * config.SCREEN_STRIKES)
        self.assertIn(rig.screen, ("clock", "right_now"))
        self.assertEqual(rig.device.restarts, [])

    def test_up_dismisses_it(self):
        rig = self.rig()
        rig.store.put("air", {"aqi": 180}, DEC)
        rig.start()
        self.assertEqual(rig.screen, "smoke_alert")
        rig.device.keys = ["up"]
        rig.run(1)
        self.assertIn(rig.screen, ("clock", "right_now"))
        for _ in range(70):
            rig.run(10)
            self.assertNotEqual(rig.screen, "smoke_alert")


EXTREMES = dict(aqi=500, snow={"diamond": 99.0, "bachelor": 99.0},
                forecast=[(24, 30.0, 100000)])


class LookTests(unittest.TestCase):
    def pictures(self):
        """(screen, store) for each look, ordinary and extreme."""
        yield smoke_alert, loud()
        yield smoke_alert, store(**EXTREMES)
        yield powder_alert, loud()
        yield powder_alert, store(snow={"diamond": 99.0})
        yield powder_alert, store(snow={"bachelor": 99.0})
        yield river_alert, loud()
        yield river_alert, store(ft=30.0)
        yield river_alert, store(cfs=40000, forecast=[(24, 9.0, 100000)])
        yield river_alert, store(forecast=[(12, 18.5, None), (88, 30.0, None)])

    def test_what_they_say(self):
        said = [strings(drawn(screen, s)) for screen, s in self.pictures()]
        self.assertEqual(said, [
            ["SMOKE", "UNHEALTHY", "152", "AQI"],
            ["SMOKE", "HAZARDOUS", "500", "AQI"],
            ["POWDER DAY", "DIAMOND LAKE", '12"'],
            ["POWDER DAY", "DIAMOND LAKE", '99"'],
            ["POWDER DAY", "MT BACHELOR", '99"'],
            ["HIGH WATER", "ROGUE AT GRANTS PASS", "19.2", "FT"],
            ["HIGH WATER", "ROGUE AT GRANTS PASS", "30.0", "FT"],
            ["RISE SOON", "ROGUE AT GRANTS PASS", "100,000", "CFS",
             "CREST WED 12 PM"],
            ["HIGH SOON", "ROGUE AT GRANTS PASS", "30.0", "FT",
             "CREST SAT 4 AM"]])

    def test_high_water_now_is_the_current_stage_whatever_is_coming(self):
        s = store(ft=18.4, forecast=[(24, 25.0, 90000)])
        self.assertEqual(strings(drawn(river_alert, s)),
                         ["HIGH WATER", "ROGUE AT GRANTS PASS", "18.4", "FT"])

    def test_text_is_on_black_inside_the_bars_and_apart(self):
        for screen, s in self.pictures():
            picture = drawn(screen, s, seconds=0.4)
            if screen is powder_alert:
                self.assertEqual(bright_beside_text(picture), [])
            else:
                self.assertEqual(bright_around_text(picture), [], screen.NAME)
            boxes = list(picture.boxes.values())
            for i, box in enumerate(boxes):
                self.assertGreaterEqual(box[1], 0, box)
                self.assertLessEqual(box[3], 128, box)
                self.assertGreaterEqual(box[2], 3, box)  # clear of the bars
                self.assertLess(box[4], 61, box)
                for other in boxes[i + 1:]:
                    self.assertFalse(overlaps(box, other), (box, other))

    def test_bars_move_and_leave_the_stale_dot_alone(self):
        for screen, s in (next(self.pictures()),):
            still = lit(drawn(screen, s))
            moved = drawn(screen, s)
            moved.rect(126, 62, 2, 2, gfx.SUN)
            for frame in range(40):
                screen.tick(moved, s, DEC, frame * 0.06)
            after = lit(moved)
            for x in (126, 127):
                self.assertEqual(after[x, 63], gfx.snap(gfx.SUN))
            self.assertNotEqual({at for at in still if at[1] < 3},
                                {at for at in after if at[1] < 3})
            # A jump in time ends on the same picture as drawing straight to it.
            straight = drawn(screen, s, seconds=2.34)
            wandered = drawn(screen, s, seconds=0.5)
            screen.tick(wandered, s, DEC, 2.34)
            self.assertEqual(lit(wandered), lit(straight))

    def test_the_rider_crosses_and_comes_round_again(self):
        s = store(snow={"shasta": 12.0})
        picture = drawn(powder_alert, s)
        orange = powder_alert._CLOTHES["j"] & 0xFFFFFF

        def rider(seconds):
            powder_alert.tick(picture, s, DEC, seconds)
            return [x for (x, y), color in lit(picture).items()
                    if color == orange]

        self.assertGreater(min(rider(1.5)), max(rider(3.5)))
        self.assertEqual(rider(1.5), rider(6.5))

    def test_no_bright_fill(self):
        for screen, s in self.pictures():
            if screen is powder_alert:
                continue  # a picture, with an edge to its text
            picture = drawn(screen, s)
            middle = [at for at in lit(picture) if 3 <= at[1] < 61]
            self.assertLess(len(middle), 128 * 58 // 4, screen.NAME)


if __name__ == "__main__":
    unittest.main()
