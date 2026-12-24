import importlib
import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)
sys.path.append(os.path.join(ROOT, "tools"))

import config
import font
import gfx
import timeutil
from fakes import NOW, Bitmap, Palette, fixture_store

SCREENS = [importlib.import_module("screens." + name[:-3])
           for name in sorted(os.listdir(os.path.join(ROOT, "screens")))
           if name.endswith(".py") and name != "__init__.py"]
NOON = timeutil.parse_iso("2026-12-22T20:00")  # 12 noon Pacific


class Recorder(gfx.Surface):
    """A surface that notes where each piece of text went."""

    def __init__(self):
        self.boxes = {}  # (x, y) asked for -> (string, left, top, right, bottom)
        super().__init__(Bitmap(128, 64, 256), Palette(256))

    def text(self, s, x, y, rgb, size=1, align=0):
        width = super().text(s, x, y, rgb, size, align)
        left = math.floor(x - width * align + 0.5)
        height = 7 * size if size else 5
        self.boxes[(x, y)] = (str(s), left, y, left + width, y + height)
        return width


def lit(s):
    return {(x, y): s.palette[s.bitmap[x, y]]
            for y in range(64) for x in range(128) if s.bitmap[x, y]}


def plain(rgb):
    """The color in the palette for one of pictures.py's."""
    return rgb & 0xFFFFFF


def bright_beside_text(s):
    """[(text, x, y)] of pixels touching a letter that are neither black nor
    part of one: bright text on a picture needs an edge to stand out."""
    letters = {}
    for string, left, top, _, bottom in s.boxes.values():
        size = {5: 0, 7: 1, 14: 2, 28: 4}[bottom - top]
        for ch in string.upper():
            for column in font.glyph(ch, size):
                for row in range(bottom - top):
                    if column >> row & 1:
                        letters[left, top + row] = string
                left += 1
            left += size or 1
    return [(string, x + i, y + j) for (x, y), string in letters.items()
            for i in (-1, 0, 1) for j in (-1, 0, 1)
            if (x + i, y + j) not in letters and s.peek(x + i, y + j)]


def drawn(screen, store, now=NOW, seconds=None):
    s = Recorder()
    screen.draw(s, store, now)
    if seconds is not None:
        screen.tick(s, store, now, seconds)
    return s


def home_store(**values):
    store = fixture_store()
    store.get("home").update(values)
    return store


def overlaps(a, b):
    return a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]


NO_VALUES = dict(temp=None, feels=None, code=None, wind_mph=None,
                 wind_dir=None, cloud=None, hi=None, lo=None, hours=[])
EXTREMES = (
    dict(temp=104, feels=110, hi=112, lo=100, wind_mph=100, wind_dir=315),
    dict(temp=-8, feels=-28, hi=-5, lo=-15, wind_mph=100, wind_dir=315),
    dict(temp=104.4, feels=-8, hi=104, lo=-8, code=67),
)


class EveryScreenTests(unittest.TestCase):
    def test_interface(self):
        self.assertTrue(SCREENS)
        for screen in SCREENS:
            self.assertEqual("screens." + screen.NAME, screen.__name__)
            self.assertIsInstance(screen.NEEDS, tuple)

    def test_draws_with_fixtures(self):
        for screen in SCREENS:
            with self.subTest(screen.NAME):
                s = drawn(screen, fixture_store())
                self.assertTrue(lit(s))
                for seconds in (0.05, 1.3, 9.9, 100.0):
                    screen.tick(s, fixture_store(), NOW, seconds)

    def test_draws_with_every_value_missing(self):
        for screen in SCREENS:
            with self.subTest(screen.NAME):
                self.assertTrue(lit(drawn(screen, home_store(**NO_VALUES),
                                          seconds=1.0)))

    def test_extreme_values_keep_text_on_the_panel_and_apart(self):
        longest_date = timeutil.parse_iso("2027-09-29T19:59")  # WED SEP 29
        for screen in SCREENS:
            for values in EXTREMES:
                for now in (NOW, longest_date):
                    with self.subTest(screen.NAME, values=values, now=now):
                        store = home_store(**values)
                        store.put("home", store.get("home"), now)
                        boxes = list(drawn(screen, store, now).boxes.values())
                        for box in boxes:
                            self.assertGreaterEqual(box[1], 0, box)
                            self.assertLessEqual(box[3], 128, box)
                            self.assertLessEqual(box[4], 64, box)
                        for i, a in enumerate(boxes):
                            for b in boxes[i + 1:]:
                                self.assertFalse(overlaps(a, b), (a, b))

    def test_text_on_a_picture_keeps_its_edge(self):
        for screen in SCREENS:
            if not hasattr(screen, "pictures"):
                continue
            store = fixture_store()
            for _ in range(len(config.MOUNTAIN_KEYS)):
                if hasattr(screen, "advance"):
                    screen.advance(store, NOW)
                s = drawn(screen, store)
                for seconds in (0, 0.7, 2.9, 8.8):
                    screen.tick(s, store, NOW, seconds)
                    self.assertEqual(bright_beside_text(s), [], screen.NAME)

    def test_colors_leave_room_in_the_palette(self):
        for screen in SCREENS:
            if hasattr(screen, "pictures"):
                s = drawn(screen, fixture_store(), seconds=3.0)
                self.assertLess(len(s._colors), 256, screen.NAME)

    def test_motion_spares_the_mark_for_old_data(self):
        for screen in SCREENS:
            if screen.NAME == "aurora":  # its field covers the whole panel
                continue
            store = fixture_store()
            s = drawn(screen, store)
            s.rect(126, 62, 2, 2, gfx.SUN)
            for i in range(40):
                screen.tick(s, store, NOW, i * 0.37)
                for x, y in ((126, 62), (127, 62), (126, 63), (127, 63)):
                    self.assertEqual(lit(s).get((x, y)), gfx.snap(gfx.SUN),
                                     screen.NAME)

    def test_motion_leaves_no_trail(self):
        for screen in SCREENS:
            if screen.NAME == "aurora":
                continue
            with self.subTest(screen.NAME):
                store = fixture_store()
                straight = drawn(screen, store, seconds=3.3)
                wandered = drawn(screen, store, seconds=1.1)
                for seconds in (2.2, 3.3):
                    screen.tick(wandered, store, NOW, seconds)
                self.assertEqual(lit(wandered), lit(straight))


def strings(s):
    return [box[0] for box in s.boxes.values()]


class ClockTests(unittest.TestCase):
    def setUp(self):
        self.clock = importlib.import_module("screens.clock")

    def test_time_date_and_temperature(self):
        self.assertEqual(strings(drawn(self.clock, fixture_store())),
                         ["5:20", "TUE DEC 22", "41°"])

    def test_no_temperature_without_fresh_enough_data(self):
        store = fixture_store(NOW - 13 * 3600)
        self.assertEqual(strings(drawn(self.clock, store)),
                         ["5:20", "TUE DEC 22"])
        self.assertEqual(self.clock.NEEDS, ())
        self.assertEqual(self.clock.USES, ("home",))

    def test_tick_redraws_the_time_when_the_minute_turns(self):
        store = fixture_store()
        s = drawn(self.clock, store)
        s.rect(126, 62, 2, 2, gfx.SUN)  # the stale marker must survive
        self.clock.tick(s, store, NOW + 60, 2.0)
        fresh = drawn(self.clock, store, NOW + 60, seconds=2.0)
        fresh.rect(126, 62, 2, 2, gfx.SUN)
        self.assertEqual(lit(s), lit(fresh))

    def test_snow_falls_behind_the_lettering(self):
        store = fixture_store()
        s = drawn(self.clock, store)
        self.clock.tick(s, store, NOW, 1000.0)
        _, left, top, right, bottom = next(
            box for box in s.boxes.values() if box[0] == "5:20")
        ink = {at for at in lit(s)
               if left <= at[0] < right and top <= at[1] < bottom}
        before = {at: lit(s)[at] for at in ink}
        for i in range(200):
            self.clock.tick(s, store, NOW, i * 0.1)
            now_lit = lit(s)
            self.assertEqual({at: now_lit.get(at) for at in ink}, before)

    def test_the_picture_follows_the_sun(self):
        def light(hour):
            now = timeutil.parse_iso("2026-12-22T08:00Z") + hour * 3600
            return self.clock._light(fixture_store(), now)

        self.assertEqual([light(hour) for hour in (3, 8, 12, 16, 20)],
                         ["night", "morning", "day", "evening", "night"])


class RightNowTests(unittest.TestCase):
    def setUp(self):
        self.screen = importlib.import_module("screens.right_now")

    def test_readings(self):
        self.assertEqual(
            strings(drawn(self.screen, fixture_store())),
            ["HI 46", "LO 34", "41°", "CLEAR",
             "FEELS 37°   WIND 1 NW"])

    def test_every_weather_code_has_words_and_a_picture(self):
        groups = {"clear": (0, 1), "partly": (2,), "cloudy": (3,),
                  "fog": (45, 48),
                  "rain": (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82),
                  "snow": (71, 73, 75, 77, 85, 86), "thunder": (95, 96, 99)}
        for group, codes in groups.items():
            for code in codes:
                self.assertEqual(self.screen.group(code), group, code)
                s = drawn(self.screen, home_store(code=code), NOON)
                self.assertNotIn("--", strings(s))
                self.assertEqual(self.screen._weather, (group, False), code)
                self.assertGreater(len(lit(s)), 3000, code)

    def test_night_has_its_own_picture_in_every_weather(self):
        for code in (0, 2, 3, 45, 61, 71, 95, None):
            day, night = [drawn(self.screen, home_store(code=code), now)
                          for now in (NOON, NOW)]
            self.assertNotEqual(lit(day), lit(night), code)

    def test_only_wet_weather_and_stars_move(self):
        for code, now, moves in ((61, NOON, True), (71, NOON, True),
                                 (95, NOON, True), (0, NOON, False),
                                 (3, NOON, False), (0, NOW, True)):
            store = home_store(code=code)
            s = drawn(self.screen, store, now)
            first = lit(s)
            self.screen.tick(s, store, now, 2.2)
            self.assertEqual(lit(s) != first, moves, code)


class AuroraTests(unittest.TestCase):
    def setUp(self):
        self.aurora = importlib.import_module("screens.aurora")

    def test_fills_the_panel_and_then_moves_only_the_palette(self):
        s = drawn(self.aurora, fixture_store())
        slots = bytes(s.bitmap[x, y] for y in range(64) for x in range(128))
        self.assertNotIn(0, slots)
        self.assertLessEqual(max(slots), 240)
        colors = [s.palette[i] for i in range(256)]
        self.aurora.tick(s, fixture_store(), NOW, 2.0)
        self.assertEqual(
            slots,
            bytes(s.bitmap[x, y] for y in range(64) for x in range(128)))
        self.assertNotEqual(colors, [s.palette[i] for i in range(256)])
        self.assertEqual(s.palette[0], 0)

    def test_field_follows_the_mockups_formula(self):
        field = self.aurora._make_field()
        for y in range(64):
            for x in range(128):
                height = ((math.sin(x * 0.07)
                           + math.sin(x * 0.031 + y * 0.05) * 1.5
                           + math.sin(x * 0.19 + y * 0.02) * 0.4) * 7 + 64)
                step = int(height * 0.25 % 12 * 4 + 0.5) % 48
                self.assertEqual((field[y * 128 + x] - 1) % 48, step, (x, y))

    def test_edges_are_darker_than_the_middle(self):
        s = drawn(self.aurora, fixture_store())

        def brightness(y):
            total = 0
            for x in range(128):
                rgb = s.palette[s.bitmap[x, y]]
                total += (rgb >> 16) + (rgb >> 8 & 255) + (rgb & 255)
            return total

        self.assertLess(brightness(0), brightness(31))
        self.assertLess(brightness(63), brightness(31))

    def palette(self, s, t):
        self.aurora.tick(s, None, None, t)
        return [s.palette[i] for i in range(241)]

    def assert_close(self, a, b):
        """No channel differs by more than one of the panel's levels."""
        for x, y in zip(a, b):
            for shift in (16, 8, 0):
                self.assertLessEqual(
                    abs((x >> shift & 255) - (y >> shift & 255)), 37)

    def test_glides_between_the_color_steps(self):
        s = drawn(self.aurora, fixture_store())
        # One second holds under 5 of the 48 steps but about 16 frames.
        frames = [self.palette(s, i * 0.06) for i in range(17)]
        changes = sum(a != b for a, b in zip(frames, frames[1:]))
        self.assertGreaterEqual(changes, 14)
        for a, b in zip(frames, frames[1:]):
            self.assert_close(a, b)

    def test_loops_without_a_jump_where_the_time_wraps(self):
        s = drawn(self.aurora, fixture_store())
        wrap = config.MOTION_WRAP_MS / 1000
        first = self.palette(s, 0)
        last = self.palette(s, wrap - 0.001)
        self.assert_close(last, first)
        self.palette(s, 5)
        self.assertEqual(self.palette(s, wrap), first)

    def test_needs_no_data_or_time(self):
        self.assertEqual(self.aurora.NEEDS, ())
        self.aurora.draw(Recorder(), None, None)

    def test_the_next_screen_gets_its_own_colors_back(self):
        clock = importlib.import_module("screens.clock")
        store = fixture_store()
        s = drawn(self.aurora, store)
        self.aurora.tick(s, store, NOW, 3.0)
        clock.draw(s, store, NOW)
        self.assertEqual(lit(s), lit(drawn(clock, store)))


if __name__ == "__main__":
    unittest.main()
