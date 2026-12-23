"""The main loop's decisions, run against pretend hardware and network."""

import contextlib
import io
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)
sys.path.append(os.path.join(ROOT, "tools"))

import app
import config
import gfx
import net
from fakes import (FIXTURES, NOW, SETTINGS, Bitmap, Palette,
                   fixture_store)
from rotation import Rotation
from screens import aurora, clock, down_the_rogue, right_now
from sources import home, river, river_week, roads
from store import Store

UNSET = 946684800  # a board that has just powered on


class Device:
    def __init__(self, epoch=UNSET):
        self.seconds = 0.0
        self._epoch = epoch
        self.keys = []
        self.lights = []
        self.frames = 0
        self.restarts = []  # seconds at which restart() was asked for
        self.free = 1900000

    def free_memory(self):
        return self.free

    def reset_reason(self):
        return "POWER_ON"

    def button(self):
        return self.keys.pop(0) if self.keys else None

    def show(self):
        self.frames += 1

    def light(self, state):
        self.lights.append(state)

    def ms(self):
        return int(self.seconds * 1000)

    def sleep(self, seconds):
        self.seconds += seconds

    def epoch(self):
        return self._epoch + int(self.seconds)

    def set_epoch(self, epoch):
        self._epoch = epoch - int(self.seconds)

    def restart(self):
        self.restarts.append(self.seconds)


class Network:
    """Replies with fixture data; failing holds the names that do not."""

    def __init__(self, device):
        self.device = device
        self.up = True
        self.online = False
        self.failing = set()
        self.log = []  # (seconds, what)
        self.data = fixture_store()

    def connected(self):
        return self.online and self.up

    def connect(self):
        self.log.append((self.device.seconds, "connect"))
        self.online = self.up
        return self.online

    def reconnect(self):
        self.log.append((self.device.seconds, "reconnect"))
        self.online = False

    def fetch(self, source, settings):
        self.log.append((self.device.seconds, source.NAME))
        self.device.sleep(2)  # a download freezes the panel
        if source.NAME in self.failing:
            raise net.FetchError("status 500")
        self.device.set_epoch(NOW + int(self.device.seconds))
        return self.data.get(source.NAME)

    def fetched(self):
        return [what for _, what in self.log
                if what not in ("connect", "reconnect")]


class Rig:
    def __init__(self, epoch=UNSET, settings=SETTINGS,
                 screens=(clock, right_now, aurora), sources=(home,
                                                             river_week)):
        self.device = Device(epoch)
        self.network = Network(self.device)
        self.surface = gfx.Surface(Bitmap(128, 64, 256), Palette(256))
        self.store = Store(dict(settings),
                           {s.NAME: s.REFRESH_S for s in sources})
        self.rotation = Rotation(config, screens)
        self.app = app.App(self.surface, self.store, self.rotation,
                           sources, river_week, self.device,
                           self.network)

    def quiet(self, call, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            call(*args)
        return out.getvalue()

    def start(self):
        return self.quiet(self.app.start)

    def run(self, seconds, frame=0.25):
        def loop():
            end = self.device.seconds + seconds
            while self.device.seconds < end:
                self.app.step()
                self.device.sleep(frame)
        return self.quiet(loop)

    @property
    def screen(self):
        return self.app.screen.NAME

    def marker(self):
        s = self.surface
        return s.palette[s.bitmap[127, 63]] == gfx.snap(gfx.SUN)


class StartTests(unittest.TestCase):
    def test_loads_then_shows_the_first_screen_with_the_time_set(self):
        rig = Rig()
        rig.start()
        self.assertEqual(rig.network.fetched(), ["home"])
        self.assertEqual(rig.screen, "right_now")
        self.assertGreaterEqual(rig.device.frames, 2)  # LOADING, then screen
        self.assertEqual(rig.device.lights[-2:], ["fetch", "off"])

    def test_without_wifi_and_time_runs_aurora_until_both_arrive(self):
        rig = Rig()
        rig.network.up = False
        rig.start()
        self.assertEqual(rig.screen, "aurora")
        rig.run(600)
        self.assertEqual(rig.screen, "aurora")
        self.assertEqual(rig.device.restarts, [])
        tries = [at for at, what in rig.network.log if what == "connect"]
        self.assertTrue(4 <= len(tries) <= 6, tries)
        rig.network.up = True
        rig.run(150)
        self.assertIn(rig.screen, ("clock", "right_now"))

    def test_wifi_lost_later_keeps_the_clock_going_without_restart(self):
        rig = Rig()
        rig.start()
        rig.network.up = False
        seen = set()
        for _ in range(13 * 360):
            rig.run(10)
            seen.add(rig.screen)
        self.assertEqual(rig.device.restarts, [])
        self.assertEqual(rig.screen, "clock")  # home has expired
        self.assertEqual(rig.network.fetched(), ["home"])

    def test_missing_coordinates_skip_their_sources_and_still_get_time(self):
        rig = Rig(settings={})
        rig.start()
        self.assertEqual(rig.network.fetched(), ["river_week"])
        self.assertEqual(rig.screen, "clock")


class RotationTests(unittest.TestCase):
    def test_screens_change_every_ten_seconds_and_animate(self):
        rig = Rig()
        rig.start()
        frames = rig.device.frames
        rig.run(9)
        self.assertEqual(rig.screen, "right_now")
        self.assertGreater(rig.device.frames, frames + 20)
        rig.run(2)
        self.assertEqual(rig.screen, "clock")
        rig.run(10)
        self.assertEqual(rig.screen, "right_now")

    def test_buttons(self):
        rig = Rig()
        rig.start()
        rig.device.keys = ["up"]
        rig.run(1)
        self.assertEqual(rig.screen, "clock")
        rig.device.keys = ["down"]
        rig.run(60)
        self.assertEqual(rig.screen, "aurora")
        rig.device.keys = ["down"]
        rig.run(1)
        self.assertEqual(rig.screen, "clock")


class Still:
    NAME = "clock"
    NEEDS = ()
    USES = ("home",)
    STILL = True

    @staticmethod
    def draw(s, store, now):
        s.clear()

    @staticmethod
    def tick(s, store, now, t):
        pass


class FetchTests(unittest.TestCase):
    def fetch_times(self, rig):
        return [at for at, what in rig.network.log if what == "home"]

    def test_behind_a_still_screen_as_soon_as_due(self):
        rig = Rig(screens=(Still, aurora))
        rig.start()
        rig.run(2000)
        gaps = [b - a for a, b in zip(self.fetch_times(rig),
                                      self.fetch_times(rig)[1:])]
        self.assertTrue(gaps)
        for gap in gaps:
            self.assertTrue(900 <= gap <= 915, gaps)

    def test_with_only_moving_screens_after_two_minutes_overdue(self):
        rig = Rig()
        rig.start()
        rig.run(2400)
        gaps = [b - a for a, b in zip(self.fetch_times(rig),
                                      self.fetch_times(rig)[1:])]
        self.assertTrue(gaps)
        for gap in gaps:
            self.assertTrue(1020 <= gap <= 1035, gaps)

    def test_only_at_a_screen_change(self):
        rig = Rig()
        rig.start()
        rig.run(1015)
        changed = []
        original = rig.app.change

        def change(*args, **kwargs):
            changed.append(rig.device.seconds)
            original(*args, **kwargs)

        rig.app.change = change
        rig.run(60)
        self.assertEqual(len(self.fetch_times(rig)), 2)
        self.assertIn(self.fetch_times(rig)[1], changed)

    def test_not_during_aurora_until_data_is_about_to_expire(self):
        rig = Rig()
        rig.start()
        rig.device.keys = ["down"]
        rig.run(1)
        rig.run(10 * 3600)
        self.assertEqual(len(self.fetch_times(rig)), 1)
        rig.run(3700)
        self.assertEqual(len(self.fetch_times(rig)), 2)
        self.assertEqual(rig.screen, "aurora")


OPEN_METEO = {"home", "mountains", "recent_snow", "freezing", "air"}


class Everything:
    """A screen that puts all the sources in use."""

    NAME = "right_now"
    NEEDS = ()
    USES = tuple(source.NAME for source, _ in FIXTURES)
    draw = staticmethod(lambda s, store, now: s.clear())
    tick = staticmethod(lambda s, store, now, t: None)


class TroubleTests(unittest.TestCase):
    def test_outage_restarts_only_once_the_data_has_expired(self):
        rig = Rig()
        rig.start()
        fetched_at = rig.device.seconds
        rig.network.failing = {"home", "river_week"}
        out = rig.run(11.9 * 3600, 1)
        self.assertEqual(rig.device.restarts, [])
        self.assertIsNotNone(rig.store.get("home"))
        self.assertIn(("reconnect"), [what for _, what in rig.network.log])
        rig.run(3600, 1)
        first = rig.device.restarts[0] - fetched_at
        # What is lost is home's reading, which had just become unfit to show.
        self.assertTrue(config.EXPIRE_SECONDS < first
                        < config.EXPIRE_SECONDS + 400, first)
        self.assertIn("status 500", out)
        for secret in SETTINGS.values():
            self.assertNotIn(secret, out)

    def test_boot_without_internet_restarts_after_an_hour_not_in_a_loop(self):
        rig = Rig()
        rig.network.failing = {"home", "river_week"}
        rig.start()
        rig.run(3590, 1)
        self.assertEqual(rig.device.restarts, [])
        self.assertEqual(rig.screen, "aurora")
        rig.run(200, 1)
        self.assertTrue(3600 <= rig.device.restarts[0] < 3700,
                        rig.device.restarts)

    def test_reconnecting_keeps_the_data(self):
        rig = Rig()
        rig.start()
        rig.network.failing = {"home"}
        rig.run(2 * 3600, 1)
        self.assertIn("reconnect", [what for _, what in rig.network.log])
        self.assertIsNotNone(rig.store.get("home"))
        self.assertEqual(rig.device.restarts, [])

    def rig_with_everything(self):
        rig = Rig(screens=(Everything, aurora),
                  sources=tuple(source for source, _ in FIXTURES))
        rig.network.failing = set(OPEN_METEO)
        return rig

    def working(self, rig):
        """Sources in season that are not failing."""
        return {s.NAME for s, _ in FIXTURES} - OPEN_METEO

    def test_one_service_down_at_boot_still_gives_the_time_and_the_rest(self):
        rig = self.rig_with_everything()
        rig.start()
        self.assertIsNotNone(rig.app.now())
        self.assertEqual(rig.screen, "right_now")
        for name in self.working(rig):
            self.assertIsNotNone(rig.store.get(name), name)
        fetched = rig.network.fetched()
        self.assertEqual(fetched[:2], ["home", "river_week"])  # time early
        self.assertEqual(len(set(fetched[:12])), 12)  # the sweep, each once
        self.assertIn("reconnect", [what for _, what in rig.network.log])

    def test_a_sweep_cut_short_resumes_where_it_stopped(self):
        rig = self.rig_with_everything()
        rig.network.failing = {s.NAME for s, _ in FIXTURES}
        connect = rig.network.connect

        def once():  # the network cannot be rejoined after the reconnect
            rig.network.up = not any(
                what == "reconnect" for _, what in rig.network.log)
            return connect()

        rig.network.connect = once
        rig.start()
        first = rig.network.fetched()
        self.assertLess(len(first), 12)
        rig.network.connect = connect
        rig.network.up = True
        rig.network.failing = set(OPEN_METEO)
        rig.run(130)
        later = rig.network.fetched()[len(first):]
        self.assertNotIn(later[0], first)
        for name in self.working(rig):
            self.assertIsNotNone(rig.store.get(name), name)


class StandingInTests(unittest.TestCase):
    """Aurora is up only because no other screen can be shown."""

    def rig(self):
        return Rig(screens=(right_now, aurora), sources=(home, river_week))

    def test_downloads_go_on_after_the_data_has_expired(self):
        rig = self.rig()
        rig.start()
        rig.network.failing = {"home", "river_week"}
        rig.run(13 * 3600, 1)
        self.assertEqual(rig.screen, "aurora")
        rig.network.failing = set()
        rig.run(200, 1)
        self.assertEqual(rig.screen, "right_now")

    def test_data_missing_since_start_up_is_fetched(self):
        rig = self.rig()
        rig.network.failing = {"home"}
        rig.start()
        self.assertEqual(rig.screen, "aurora")
        rig.network.failing = set()
        rig.run(100)
        self.assertEqual(rig.screen, "right_now")

    def test_at_most_one_download_in_a_screen_turn(self):
        rig = Rig(screens=(right_now, aurora),
                  sources=tuple(source for source, _ in FIXTURES))
        rig.rotation.wanted = lambda now: {s.NAME for s, _ in FIXTURES}
        rig.network.failing = {s.NAME for s, _ in FIXTURES} - {"river_week"}
        rig.start()
        before = len(rig.network.fetched())
        rig.run(300)
        times = [at for at, what in rig.network.log
                 if what not in ("connect", "reconnect")][before:]
        self.assertTrue(times)
        for a, b in zip(times, times[1:]):
            self.assertGreaterEqual(b - a, config.SCREEN_SECONDS)


class UnknownTimeTests(unittest.TestCase):
    def test_a_retry_sweep_tries_two_sources_and_in_time_all_of_them(self):
        names = {s.NAME for s, _ in FIXTURES}
        rig = Rig(screens=(Everything, aurora),
                  sources=tuple(source for source, _ in FIXTURES))
        rig.network.failing = set(names)
        rig.start()
        self.assertEqual(len(rig.network.fetched()), len(names))  # start-up: all
        tried = set()
        for _ in range(len(names)):
            before = len(rig.network.fetched())
            swept_at = rig.app._swept_at
            while rig.app._swept_at == swept_at:
                rig.run(1)
            sweep = rig.network.fetched()[before:]
            self.assertTrue(1 <= len(sweep) <= 2, sweep)
            tried.update(sweep)
        self.assertEqual(tried, names)

    def test_a_retry_that_gets_the_time_goes_on_to_the_rest(self):
        rig = Rig(screens=(Everything, aurora),
                  sources=tuple(source for source, _ in FIXTURES))
        rig.network.failing = {s.NAME for s, _ in FIXTURES}
        rig.start()
        rig.network.failing = set()
        rig.run(config.RETRY_SECONDS + 30)
        for source, _ in FIXTURES:
            self.assertIsNotNone(rig.store.get(source.NAME), source.NAME)


class PrepareTests(unittest.TestCase):
    def test_aurora_is_worked_out_behind_loading(self):
        with mock.patch.object(aurora, "_field", None):
            rig = Rig()
            rig.start()
            self.assertIsNotNone(aurora._field)


class Faulty:
    """A screen whose draw or tick raises while told to."""

    NEEDS = ()

    def __init__(self, name, fault):
        self.NAME = name
        self.fault = fault
        self.draws = 0

    def draw(self, s, store, now):
        self.draws += 1
        if self.fault == "draw":
            raise KeyError("secret")

    def tick(self, s, store, now, t):
        if self.fault == "tick":
            raise KeyError("secret")


class ScreenFaultTests(unittest.TestCase):
    def rig(self, *screens):
        rig = Rig(screens=screens + (aurora,))
        rig.network.up = False
        rig.device.set_epoch(NOW)
        return rig

    def test_a_screen_that_crashes_is_passed_over(self):
        rig = self.rig(clock, Faulty("right_now", "draw"))
        out = rig.start() + rig.run(120)
        self.assertIn("KeyError on right_now", out)
        self.assertNotIn("secret", out)
        self.assertEqual(rig.screen, "clock")
        self.assertEqual(rig.device.restarts, [])

    def test_aurora_when_every_screen_fails_to_draw(self):
        faulty = (Faulty("clock", "draw"), Faulty("right_now", "draw"))
        rig = self.rig(*faulty)
        rig.start()
        self.assertEqual(rig.screen, "aurora")
        rig.run(1800)
        self.assertEqual(rig.screen, "aurora")
        self.assertEqual(rig.device.restarts, [])
        for screen in faulty:
            self.assertEqual(screen.draws, config.SCREEN_STRIKES)

    def test_repeated_tick_failures_set_the_screen_aside_for_an_hour(self):
        faulty = Faulty("clock", "tick")
        rig = self.rig(faulty)
        out = rig.start() + rig.run(1800)
        self.assertEqual(faulty.draws, config.SCREEN_STRIKES)
        self.assertEqual(out.count("KeyError"), config.SCREEN_STRIKES)
        self.assertEqual(rig.screen, "aurora")
        self.assertEqual(rig.device.restarts, [])
        faulty.fault = None
        rig.run(2000)
        self.assertEqual(rig.screen, "clock")

    def test_a_single_failure_is_forgotten_after_a_good_turn(self):
        faulty = Faulty("clock", None)
        other = Faulty("right_now", None)
        rig = self.rig(faulty, other)
        rig.start()
        for _ in range(config.SCREEN_STRIKES + 1):
            while rig.app.screen is None or rig.screen != "clock":
                rig.run(1)
            faulty.fault = "tick"
            rig.run(1)
            faulty.fault = None
            draws = faulty.draws
            rig.run(45)
            self.assertGreater(faulty.draws, draws)


class SameScreenTests(unittest.TestCase):
    def test_the_only_screen_is_redrawn_every_quarter_hour(self):
        rig = Rig(screens=(clock, aurora))
        rig.start()
        draws = []
        original = clock.draw

        def draw(*args):
            draws.append(rig.device.seconds)
            original(*args)

        with mock.patch.object(clock, "draw", draw):
            rig.network.up = False
            rig.run(3600)
        # Once as each quarter hour begins and once for stale, at 45 minutes;
        # not at every ten second turn.
        self.assertEqual(len(draws), 5, draws)
        for a, b in zip(draws, draws[1:]):
            self.assertLessEqual(b - a, 910, draws)
        self.assertEqual(rig.screen, "clock")


class TurnTests(unittest.TestCase):
    def turns(self, screens, seconds):
        """(times advanced, times drawn) of the clock, told of its turns."""
        counts = []
        original = clock.draw
        with mock.patch.object(clock, "advance", create=True,
                               new=lambda store, now: counts.append("turn")):
            with mock.patch.object(
                    clock, "draw",
                    lambda *args: counts.append("draw") or original(*args)):
                rig = Rig(screens=screens)
                rig.start()
                rig.run(seconds)
        return counts

    def test_a_screen_is_told_of_each_turn_before_it_draws(self):
        counts = self.turns((clock, aurora), 25)
        # Three turns of a lone screen: each one is new and so is drawn.
        self.assertEqual(counts, ["turn", "draw"] * 3)

    def test_motion_frames_are_not_turns(self):
        self.assertEqual(self.turns((clock, aurora), 9), ["turn", "draw"])


    def test_aurora_off_returns_to_the_same_turn(self):
        turns, drawn = [], []
        original = clock.draw
        with mock.patch.object(clock, "advance", create=True,
                               new=lambda store, now: turns.append(1)):
            with mock.patch.object(
                    clock, "draw",
                    lambda *args: drawn.append(len(turns)) or original(*args)):
                rig = Rig(screens=(clock, right_now, aurora))
                rig.start()
                while rig.screen != "clock":
                    rig.run(1)
                before = len(turns)
                for key in ("down", "down"):
                    rig.device.keys = [key]
                    rig.run(1)
                self.assertEqual(rig.screen, "clock")
                self.assertEqual(len(turns), before)
                self.assertEqual(drawn[-2:], [before, before])  # drawn again
                rig.run(20)  # round the loop: a new turn once more
                self.assertEqual(len(turns), before + 1)


class AgeingTests(unittest.TestCase):
    def test_a_lone_still_screen_blanks_a_gauge_that_grows_too_old(self):
        rig = Rig(screens=(down_the_rogue, aurora), sources=(river,))
        rig.device.set_epoch(NOW)
        rig.network.up = False
        data = rig.network.data.get("river")
        data["14361500"]["at"] = NOW - 11 * 3600
        rig.store.put("river", data, NOW)
        texts = []
        original = rig.surface.text

        def text(s, *args):
            texts.append(s)
            return original(s, *args)

        rig.surface.text = text
        rig.start()
        self.assertIn("1,370", texts)
        rig.run(3600)
        del texts[:]
        rig.run(900)
        self.assertIn("--", texts)
        self.assertNotIn("1,370", texts)


class MotionTests(unittest.TestCase):
    def test_elapsed_time_wraps_before_it_loses_precision(self):
        rig = Rig()
        rig.start()
        rig.device.keys = ["down"]
        rig.run(1)
        times = []
        with mock.patch.object(aurora, "tick",
                               lambda s, store, now, t: times.append(t)):
            rig.device.seconds += 30 * 86400 + 0.125
            rig.run(2)
        self.assertTrue(times)
        for t in times:
            self.assertTrue(0 <= t < config.MOTION_WRAP_MS / 1000, t)


def status(out):
    """The status lines of what was printed, each as {name: value}."""
    return [dict(part.split("=", 1) for part in line.split()[1:])
            for line in out.splitlines() if line.startswith("status ")]


class StatusTests(unittest.TestCase):
    def test_a_line_at_start_up(self):
        rig = Rig()
        out = rig.start()
        self.assertEqual(out, "status up_min=0 free=1900000 ok=1 failed=0"
                              " frame_ms=0 shown=1 missing=clock"
                              " reset=POWER_ON\n")

    def test_then_one_every_ten_minutes_with_what_happened_since(self):
        rig = Rig()
        rig.start()
        self.assertEqual(status(rig.run(590)), [])
        rig.device.free = 1800000
        [first] = status(rig.run(20))
        self.assertEqual(first["up_min"], "10")
        self.assertEqual(first["free"], "1800000")
        self.assertEqual((first["shown"], first["missing"]), ("2", "none"))
        self.assertNotIn("reset", first)
        rig.network.failing = {"home"}
        lines = status(rig.run(1200))
        self.assertEqual([line["up_min"] for line in lines], ["20", "30"])
        # home fell due in this stretch and failed, then was tried again.
        self.assertEqual(lines[0]["ok"], "0")
        self.assertGreater(int(lines[0]["failed"]), 0)

    def test_the_counts_start_again_after_each_line(self):
        rig = Rig()
        rig.start()
        [first] = status(rig.run(605))
        [second] = status(rig.run(600))
        # One refresh of home, at about 17 minutes.
        self.assertEqual((first["ok"], second["ok"]), ("0", "1"))

    def test_the_longest_frame_since_the_last_line(self):
        rig = Rig()
        rig.start()

        def slow(*args):
            rig.device.seconds += 3.5

        with mock.patch.object(right_now, "tick", slow):
            rig.run(1)
        [first] = status(rig.run(605))
        [second] = status(rig.run(600))
        self.assertEqual(first["frame_ms"], "3500")
        # Only the download of home, which takes two seconds.
        self.assertEqual(second["frame_ms"], "2000")

    def test_missing_names_only_screens_that_take_turns_in_season(self):
        screens = (clock, right_now, aurora, Faulty("wildfire", None),
                   Faulty("snowpack", None), Faulty("smoke_alert", None))
        rig = Rig(screens=screens)
        rig.network.up = False
        rig.device.set_epoch(NOW)  # December
        [line] = status(rig.start())
        self.assertEqual(rig.screen, "clock")
        self.assertEqual(line["missing"], "right_now,snowpack")

    def test_a_screen_whose_source_cannot_be_used_is_not_missing(self):
        needy = Faulty("road", None)
        needy.NEEDS = ("roads",)
        for settings, missing in ((SETTINGS, "right_now,road"),
                                  ({"HOME_LAT": "42.43",
                                    "HOME_LON": "-123.32"}, "right_now")):
            rig = Rig(settings=settings,
                      screens=(clock, right_now, needy, aurora),
                      sources=(home, river_week, roads))
            rig.network.up = False
            rig.device.set_epoch(NOW)
            [line] = status(rig.start())
            self.assertEqual(line["missing"], missing)

    def test_a_line_even_if_start_up_failed(self):
        rig = Rig()
        out = io.StringIO()
        with mock.patch.object(rig.rotation, "prepare",
                               side_effect=MemoryError):
            with contextlib.redirect_stdout(out):
                with self.assertRaises(MemoryError):
                    rig.app.start()
        [line] = status(out.getvalue())
        self.assertEqual(line["reset"], "POWER_ON")

    def test_nothing_private_in_it(self):
        rig = Rig()
        out = rig.start() + rig.run(1300)
        self.assertEqual(len(status(out)), 3)
        for secret in SETTINGS.values():
            self.assertNotIn(secret, out)


if __name__ == "__main__":
    unittest.main()
