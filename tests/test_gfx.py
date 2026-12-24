import os
import sys
import unittest
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)
sys.path.append(os.path.join(ROOT, "tools"))

import font
import config
import gfx
import render
from fakes import FIXTURES, NOW, Bitmap, Palette, fixture_store

WHITE = 0xFFFFFF
RED = 0xFF0000
GREEN = 0x00FF00


def surface():
    return gfx.Surface(Bitmap(128, 64, 256), Palette(256))


def lit(s):
    """{(x, y): color} of every pixel that is not black."""
    return {(x, y): s.palette[s.bitmap[x, y]]
            for y in range(64) for x in range(128) if s.bitmap[x, y]}


def picture(s, w, h):
    """The top left corner as rows of "#" and "."."""
    return ["".join("#" if s.bitmap[x, y] else "." for x in range(w))
            for y in range(h)]


class ClippingAndColorTests(unittest.TestCase):
    def test_text_above_the_top_is_the_same_text_cut_off(self):
        for size in (0, 1, 2, 4):
            whole, cut = surface(), surface()
            whole.text("34°", 5, 0, WHITE, size)
            cut.text("34°", 5, -3, WHITE, size)
            self.assertEqual(lit(cut), {(x, y - 3): c
                                        for (x, y), c in lit(whole).items()
                                        if y >= 3}, size)

    def test_text_color_may_depend_on_the_row(self):
        s = surface()
        fractions = []

        def color(k):
            fractions.append(k)
            return RED if k < 0.5 else GREEN

        s.text("I", 0, -2, color)
        self.assertEqual(fractions, [j / 7 for j in range(7)])
        self.assertEqual({c for (x, y), c in lit(s).items() if y < 2}, {RED})
        self.assertEqual({c for (x, y), c in lit(s).items() if y >= 2},
                         {GREEN})

    def test_mix(self):
        self.assertEqual(gfx.mix(0x000000, 0xFF8040, 0.5), 0x804020)
        self.assertEqual(gfx.mix(RED, GREEN, -1), RED)
        self.assertEqual(gfx.mix(RED, GREEN, 2), GREEN)

    def test_snap_gives_the_color_the_palette_would_hold(self):
        for rgb in (0, 0x123456, 0x6DDBFF, WHITE):
            s = surface()
            s.px(0, 0, rgb)
            self.assertEqual(gfx.snap(rgb), s.palette[s.bitmap[0, 0]])

    def test_dots_behind_only_show_on_black(self):
        s = surface()
        s.px(1, 0, RED)
        dots = gfx.Dots()
        dots.move(s, [(0, 0, GREEN), (1, 0, GREEN)], behind=True)
        self.assertEqual(lit(s), {(0, 0): GREEN, (1, 0): RED})
        dots.move(s, [(0, 0, WHITE)], behind=True)
        self.assertEqual(lit(s), {(0, 0): WHITE, (1, 0): RED})
        dots.move(s, [])
        self.assertEqual(lit(s), {(1, 0): RED})


class ShapeTests(unittest.TestCase):
    def test_px_off_the_panel_is_ignored(self):
        s = surface()
        for x, y in ((-1, 0), (0, -1), (128, 0), (0, 64), (-500, 900)):
            s.px(x, y, WHITE)
        self.assertEqual(lit(s), {})

    def test_shapes_are_clipped_to_the_panel(self):
        s = surface()
        s.rect(-5, -5, 7, 7, WHITE)
        self.assertEqual(set(lit(s)), {(0, 0), (1, 0), (0, 1), (1, 1)})
        s.clear()
        s.rect(126, 63, 10, 10, WHITE)
        self.assertEqual(set(lit(s)), {(126, 63), (127, 63)})
        s.clear()
        s.rect(200, 10, 5, 5, WHITE)
        s.rect(10, 10, 0, 5, WHITE)
        s.rect(10, 10, 5, -3, WHITE)
        self.assertEqual(lit(s), {})
        s.line(-3, 0, 2, 0, WHITE)
        s.disc(127, 63, 1, WHITE)
        s.text("88", 124, 60, WHITE, 4)
        s.text("88", -10, -10, WHITE, 4)
        self.assertIn((2, 0), lit(s))
        self.assertIn((127, 62), lit(s))

    def test_rect_fills_its_size(self):
        s = surface()
        s.rect(2, 3, 3, 2, WHITE)
        self.assertEqual(set(lit(s)),
                         {(x, y) for x in (2, 3, 4) for y in (3, 4)})

    def test_line_includes_both_ends(self):
        s = surface()
        s.line(0, 0, 4, 2, WHITE)
        # Halves round up, as in the mockup.
        self.assertEqual(set(lit(s)), {(0, 0), (1, 1), (2, 1), (3, 2), (4, 2)})

    def test_disc_is_the_mockup_shape(self):
        s = surface()
        s.disc(2, 2, 2, WHITE)
        self.assertEqual(picture(s, 6, 6), [
            ".###..",
            "#####.",
            "#####.",
            "#####.",
            ".###..",
            "......"])

    def test_disc_takes_a_float_radius(self):
        whole, floating, between = surface(), surface(), surface()
        whole.disc(4, 4, 2, WHITE)
        floating.disc(4, 4, 2.0, WHITE)
        self.assertEqual(lit(floating), lit(whole))
        between.disc(4, 4, 2.8, WHITE)  # reaches a column further
        self.assertIn((7, 4), lit(between))
        self.assertNotIn((8, 4), lit(between))

    def test_bitmaptools_draws_the_same(self):
        class Tools:
            calls = 0

            def fill_region(self, bitmap, x1, y1, x2, y2, value):
                # The real one swaps reversed corners, so none may be sent.
                assert 0 <= x1 < x2 <= 128 and 0 <= y1 < y2 <= 64
                self.calls += 1
                for y in range(y1, y2):
                    for x in range(x1, x2):
                        bitmap[x, y] = value

        def scene():
            s = surface()
            s.rect(0, 0, 128, 64, RED)
            s.clear()
            for args in ((-4, -4, 9, 9), (120, 60, 20, 20), (5, 5, 0, 3),
                         (200, 0, 4, 4), (10.5, 20, 2.5, 2)):
                s.rect(*args, GREEN)
            return lit(s)

        tools = Tools()
        plain = scene()
        saved = gfx.bitmaptools
        gfx.bitmaptools = tools
        try:
            self.assertEqual(scene(), plain)
        finally:
            gfx.bitmaptools = saved
        self.assertGreater(tools.calls, 0)


class LoadTests(unittest.TestCase):
    """load() fills every pixel from a bytearray of slots."""

    SLOTS = bytearray((x + y) % 200 for y in range(64) for x in range(128))

    def loaded(self):
        s = surface()
        s.load(self.SLOTS)
        return bytearray(s.peek(x, y) for y in range(64) for x in range(128))

    def test_sets_every_pixel(self):
        self.assertEqual(self.loaded(), self.SLOTS)

    def test_uses_arrayblit_where_there_is_one(self):
        calls = []

        class Tools:
            def fill_region(self, *args):
                pass

            def arrayblit(self, bitmap, data, x1, y1, x2, y2):
                # CircuitPython 9.1.1 rejects the call without all four.
                calls.append((data, x1, y1, x2, y2))
                for i, slot in enumerate(data):
                    bitmap[i % 128, i // 128] = slot

        saved = gfx.bitmaptools
        gfx.bitmaptools = Tools()
        try:
            self.assertEqual(self.loaded(), self.SLOTS)
        finally:
            gfx.bitmaptools = saved
        self.assertEqual(calls, [(self.SLOTS, 0, 0, 128, 64)])


class ColorTests(unittest.TestCase):
    def test_channels_round_to_three_bits(self):
        s = surface()
        s.px(0, 0, 0x6DDBFF)
        s.px(1, 0, 0x2492FF)
        s.px(2, 0, 0x808080)
        self.assertEqual(s.palette[s.peek(0, 0)], 0x6DDBFF)
        self.assertEqual(s.palette[s.peek(1, 0)], 0x2492FF)
        self.assertEqual(s.palette[s.peek(2, 0)], 0x929292)

    def test_colors_that_round_alike_share_a_slot(self):
        s = surface()
        s.px(0, 0, 0xFF0000)
        s.px(1, 0, 0xF80A05)
        self.assertEqual(s.peek(0, 0), s.peek(1, 0))

    def test_black_is_slot_0(self):
        s = surface()
        s.px(0, 0, WHITE)
        s.px(0, 0, 0x0A0A0A)
        self.assertEqual(s.peek(0, 0), 0)
        self.assertEqual(s.palette[0], 0)

    def test_clear_blanks_and_reuses_slots(self):
        s = surface()
        s.px(0, 0, RED)
        first = s.peek(0, 0)
        s.clear()
        self.assertEqual(lit(s), {})
        s.px(5, 5, GREEN)
        self.assertEqual(s.peek(5, 5), first)
        self.assertEqual(s.palette[first], GREEN)

    def test_more_colors_than_slots_uses_the_nearest(self):
        def color(levels):
            r, g, b = ((v * 255 + 3) // 7 for v in levels)
            return r << 16 | g << 8 | b

        every = [(r, g, b) for r in range(8) for g in range(8)
                 for b in range(8)]
        s = surface()
        for levels in every[1:256]:  # fills all 255 slots besides black
            s.px(0, 0, color(levels))
        for wanted in every[256:]:
            s.px(1, 0, color(wanted))
            got = s.palette[s.peek(1, 0)]
            def gap(levels):
                return sum((a - b) ** 2 for a, b in zip(levels, wanted))
            self.assertEqual(
                gap([round((got >> n & 255) * 7 / 255) for n in (16, 8, 0)]),
                min(map(gap, every[:256])))
        self.assertEqual(s.palette[s.bitmap[0, 0]], color(every[255]))


class TextTests(unittest.TestCase):
    def test_widths(self):
        s = surface()
        self.assertEqual(s.width("1,370", 2), 48)
        self.assertEqual(s.width("AB", 0), 7)
        self.assertEqual(s.width("AB", 1), 11)
        self.assertEqual(s.width("AB", 4), 44)
        self.assertEqual(s.width("", 4), 0)

    def test_text_returns_the_width_drawn(self):
        s = surface()
        for size in (0, 1, 2, 4):
            self.assertEqual(s.text("34°", 0, 0, WHITE, size),
                             s.width("34°", size))
        self.assertEqual(s.text("", 0, 0, WHITE), 0)

    def test_normal_and_small_lettering(self):
        s = surface()
        s.text("A1", 0, 0, WHITE)
        self.assertEqual(picture(s, 9, 7), [
            ".###...#.",
            "#...#.##.",
            "#...#..#.",
            "#...#..#.",
            "#####..#.",
            "#...#..#.",
            "#...#.###"])
        s.clear()
        s.text("A1", 0, 0, WHITE, 0)
        self.assertEqual(picture(s, 7, 5), [
            ".#...#.",
            "#.#.##.",
            "###..#.",
            "#.#..#.",
            "#.#.###"])

    def test_enlarged_corners_are_smoothed(self):
        s = surface()
        s.text("1", 0, 0, WHITE, 2)
        # As the mockup draws it.
        self.assertEqual(picture(s, 6, 14), [
            "..##..",
            ".###..",
            "####..",
            "####..",
            ".###..",
            "..##..",
            "..##..",
            "..##..",
            "..##..",
            "..##..",
            "..##..",
            ".####.",
            "######",
            "######"])

    def test_alignment(self):
        for size in (0, 1, 2, 4):
            s = surface()
            s.text("1H", 100, 0, WHITE, size, 1)
            self.assertEqual(max(x for x, _ in lit(s)), 99, size)
        s = surface()
        s.text("H", 64, 0, WHITE, 1, 0.5)  # 5 wide: 61.5 rounds up
        xs = [x for x, _ in lit(s)]
        self.assertEqual((min(xs), max(xs)), (62, 66))

    def test_takes_numbers_and_lower_case(self):
        a, b, c = surface(), surface(), surface()
        a.text(-8, 0, 0, WHITE)
        b.text("-8", 0, 0, WHITE)
        self.assertEqual(lit(a), lit(b))
        c.text("cfs", 0, 0, WHITE)
        d = surface()
        d.text("CFS", 0, 0, WHITE)
        self.assertEqual(lit(c), lit(d))

    def test_unknown_character_draws_as_a_space(self):
        for size in (0, 1, 2, 4):
            a, b = surface(), surface()
            self.assertEqual(a.text("A~B", 0, 0, WHITE, size),
                             b.text("A B", 0, 0, WHITE, size))
            self.assertEqual(lit(a), lit(b))

    def test_symbols_exist_in_both_fonts(self):
        for table in (font.NORMAL, font.SMALL):
            for ch in '°"%-':
                self.assertIn(ch, table)
        for size in (0, 1):
            for ch in '°"%-':
                s = surface()
                s.text(ch, 0, 0, WHITE, size)
                self.assertTrue(lit(s), (ch, size))


class DotsTests(unittest.TestCase):
    def test_move_restores_what_was_covered(self):
        s = surface()
        s.rect(0, 0, 10, 1, RED)
        before = lit(s)
        dots = gfx.Dots()
        dots.move(s, [(2, 0, GREEN), (20, 20, GREEN)])
        self.assertEqual(lit(s)[(2, 0)], GREEN)
        dots.move(s, [(3, 0, GREEN)])
        self.assertNotIn((20, 20), lit(s))
        self.assertEqual(lit(s)[(2, 0)], RED)
        dots.move(s, [])
        self.assertEqual(lit(s), before)

    def test_two_dots_on_one_pixel(self):
        s = surface()
        s.px(4, 4, RED)
        dots = gfx.Dots()
        dots.move(s, [(4, 4, GREEN), (4.6, 4, WHITE)])
        self.assertEqual(lit(s), {(4, 4): WHITE})
        dots.move(s, [])
        self.assertEqual(lit(s), {(4, 4): RED})

    def test_off_panel_dots_are_ignored(self):
        s = surface()
        dots = gfx.Dots()
        dots.move(s, [(-1, 0, GREEN), (0, 64, GREEN)])
        dots.move(s, [])
        self.assertEqual(lit(s), {})

    def test_forget_leaves_a_redrawn_screen_alone(self):
        s = surface()
        dots = gfx.Dots()
        dots.move(s, [(1, 1, GREEN)])
        s.clear()
        s.px(1, 1, RED)
        dots.forget()
        dots.move(s, [])
        self.assertEqual(lit(s), {(1, 1): RED})


class MacToolTests(unittest.TestCase):
    def test_fixture_store_has_every_source(self):
        store = fixture_store()
        for source, _ in FIXTURES:
            self.assertIsNotNone(store.get(source.NAME), source.NAME)
            self.assertFalse(store.stale(source.NAME, NOW))
        self.assertEqual(store.settings["HOME_LAT"], "42.43")
        self.assertEqual(store.settings["HOME_LON"], "-123.32")

    def test_png_draws_each_led_as_a_dot(self):
        s = surface()
        s.px(1, 0, RED)
        data = render.png(s.bitmap, s.palette)
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(data[16:24], (1024).to_bytes(4, "big")
                         + (512).to_bytes(4, "big"))
        start = data.index(b"IDAT")
        size = int.from_bytes(data[start - 4:start], "big")
        raw = zlib.decompress(data[start + 4:start + 4 + size])

        def rgb(x, y):
            at = y * (1 + 1024 * 3) + 1 + x * 3
            return tuple(raw[at:at + 3])

        self.assertEqual(rgb(8, 0), (0, 0, 0))  # between the dots
        self.assertEqual(rgb(12, 4), (255, 20, 20))
        self.assertEqual(rgb(4, 4), (20, 20, 20))  # unlit, as in the mockup


class DimmedTests(unittest.TestCase):
    """gfx.Dimmed turns every color down on its way to the panel."""

    LEVELS = [(v * 255 + 3) // 7 for v in range(8)]  # what a screen can ask for

    def shown(self, rgb, brightness):
        palette = Palette(256)
        gfx.Dimmed(palette, brightness)[3] = rgb
        return palette[3]

    def test_scales_each_channel_in_the_steps_the_panel_has(self):
        self.assertEqual(self.shown(0xFFFFFF, 0.5), 0x808080)
        self.assertEqual(self.shown(0xFF0000, 0.25), 0x400000)
        for rgb in (0xFFFFFF, 0x6DDBFF, 0x242424):
            for part in self.shown(rgb, 0.4).to_bytes(3, "big"):
                self.assertEqual(part % 8, 0)

    def test_full_brightness_keeps_the_brightest_white(self):
        self.assertEqual(self.shown(0xFFFFFF, 1), 0xF8F8F8)

    def test_black_stays_black_and_nothing_else_goes_out(self):
        for brightness in (0.01, 0.1, 0.5, 1):
            self.assertEqual(self.shown(0, brightness), 0)
            for level in self.LEVELS[1:]:
                self.assertGreater(self.shown(level, brightness), 0)

    def test_all_eight_levels_stay_apart_down_to_a_quarter(self):
        for percent in range(25, 101):
            shown = [self.shown(v, percent / 100) for v in self.LEVELS]
            self.assertEqual(sorted(set(shown)), shown, percent)

    def test_the_setting_is_a_usable_brightness(self):
        self.assertTrue(0.25 <= config.BRIGHTNESS <= 1)

    def test_a_surface_draws_through_it(self):
        palette = Palette(256)
        s = gfx.Surface(Bitmap(128, 64, 256), gfx.Dimmed(palette, 0.5))
        s.px(0, 0, gfx.WHITE)
        self.assertEqual(palette[s.bitmap[0, 0]], 0x808080)


if __name__ == "__main__":
    unittest.main()
