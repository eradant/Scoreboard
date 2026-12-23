"""The main loop's decisions, run against pretend hardware and network."""

import contextlib
import io
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)
sys.path.append(os.path.join(ROOT, "tools"))

import app
import config
import gfx
import net
from fakes import NOW, SETTINGS, Bitmap, Palette, fixture_store
from rotation import Rotation
from screens import aurora, clock, right_now
from sources import home, river_week
from store import Store

UNSET = 946684800  # a board that has just powered on


class Device:
    def __init__(self, epoch=UNSET):
        self.seconds = 0.0
        self._epoch = epoch
        self.keys = []
        self.lights = []
        self.frames = 0
        self.restarts = 0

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
        self.restarts += 1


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
                 screens=(clock, right_now, aurora)):
        self.device = Device(epoch)
        self.network = Network(self.device)
        self.surface = gfx.Surface(Bitmap(128, 64, 256), Palette(256))
        self.store = Store(dict(settings), {home.NAME: home.REFRESH_S,
                                            river_week.NAME:
                                            river_week.REFRESH_S})
        self.rotation = Rotation(config, screens)
        self.app = app.App(self.surface, self.store, self.rotation,
                           (home, river_week), river_week, self.device,
                           self.network)

    def quiet(self, call, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            call(*args)
        return out.getvalue()

    def start(self):
        return self.quiet(self.app.start)

    def run(self, seconds):
        def loop():
            end = self.device.seconds + seconds
            while self.device.seconds < end:
                self.app.step()
                self.device.sleep(0.25)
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
        self.assertEqual(rig.device.restarts, 0)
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
        self.assertEqual(rig.device.restarts, 0)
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


class TroubleTests(unittest.TestCase):
    def test_every_source_failing_reconnects_then_restarts(self):
        rig = Rig()
        rig.start()
        rig.network.failing = {"home", "river_week"}
        out = rig.run(3 * 3600)
        whats = [what for _, what in rig.network.log]
        self.assertIn("reconnect", whats)
        self.assertGreaterEqual(rig.device.restarts, 1)
        self.assertIn("status 500", out)
        for secret in SETTINGS.values():
            self.assertNotIn(secret, out)

    def test_amber_marker_once_data_is_stale(self):
        rig = Rig()
        rig.start()
        self.assertFalse(rig.marker())
        rig.network.failing = {"home"}
        rig.run(3000)
        self.assertTrue(rig.marker())

    def test_a_screen_that_crashes_is_passed_over(self):
        class Broken(Still):
            NAME = "right_now"
            NEEDS = ()
            STILL = False

            @staticmethod
            def draw(s, store, now):
                raise KeyError("oops")

        rig = Rig(screens=(clock, Broken, aurora))
        rig.network.up = False
        rig.device.set_epoch(NOW)

        class Stop(Exception):
            pass

        def sleep(seconds):
            rig.device.seconds += max(seconds, 0.25)
            if rig.device.seconds > 120:
                raise Stop

        rig.device.sleep = sleep
        out = rig.quiet(lambda: self.assertRaises(Stop, rig.app.run))
        self.assertIn("KeyError", out)
        self.assertEqual(rig.screen, "clock")
        self.assertEqual(rig.device.restarts, 0)


if __name__ == "__main__":
    unittest.main()
