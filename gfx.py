"""Drawing surface for the 128 x 64 panel, 3 bits per color channel.

Coordinates may be floats and may lie off the panel. Colors are 0xRRGGBB.
"""

import math

import font

try:
    import bitmaptools
except ImportError:
    bitmaptools = None

WIDTH = 128
HEIGHT = 64
_SLOTS = 256


def _levels(key):
    """(red, green, blue), each 0-7, of a 9-bit color key."""
    return key >> 6, key >> 3 & 7, key & 7


class Surface:
    def __init__(self, bitmap, palette):
        """bitmap holds WIDTH x HEIGHT slots of a 256-color palette."""
        self.bitmap = bitmap
        self.palette = palette
        self.palette[0] = 0
        self.clear()

    def clear(self):
        """All black, with every other palette slot free again."""
        self._slots = {0: 0}  # color key -> palette slot
        self._keys = [0]  # palette slot -> color key
        self._fill(0, 0, WIDTH, HEIGHT, 0)

    def _slot(self, rgb):
        # Each channel rounds to the nearest of eight levels.
        key = (((rgb >> 16 & 255) * 7 + 127) // 255 << 6
               | ((rgb >> 8 & 255) * 7 + 127) // 255 << 3
               | ((rgb & 255) * 7 + 127) // 255)
        slot = self._slots.get(key)
        if slot is None:
            if len(self._keys) < _SLOTS:
                slot = len(self._keys)
                self._keys.append(key)
                red, green, blue = ((v * 255 + 3) // 7 for v in _levels(key))
                self.palette[slot] = red << 16 | green << 8 | blue
            else:
                slot = self._nearest(key)
            self._slots[key] = slot
        return slot

    def _nearest(self, key):
        wanted = _levels(key)

        def distance(slot):
            return sum((a - b) * (a - b)
                       for a, b in zip(_levels(self._keys[slot]), wanted))

        return min(range(_SLOTS), key=distance)

    def peek(self, x, y):
        """The palette slot at a pixel, 0 off the panel."""
        x, y = int(x), int(y)
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            return self.bitmap[x, y]
        return 0

    def poke(self, x, y, slot):
        x, y = int(x), int(y)
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            self.bitmap[x, y] = slot

    def px(self, x, y, rgb):
        x, y = int(x), int(y)
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            self.bitmap[x, y] = self._slot(rgb)

    def _fill(self, x1, y1, x2, y2, slot):
        """Fill an area already clipped and not empty; x2, y2 are outside it."""
        if bitmaptools:
            bitmaptools.fill_region(self.bitmap, x1, y1, x2, y2, slot)
        else:
            bitmap = self.bitmap
            for y in range(y1, y2):
                for x in range(x1, x2):
                    bitmap[x, y] = slot

    def rect(self, x, y, w, h, rgb):
        x, y = int(x), int(y)
        x2 = min(x + math.ceil(w), WIDTH)
        y2 = min(y + math.ceil(h), HEIGHT)
        x, y = max(x, 0), max(y, 0)
        if x < x2 and y < y2:
            self._fill(x, y, x2, y2, self._slot(rgb))

    def line(self, x0, y0, x1, y1, rgb):
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(int(n) + 1):
            self.px(math.floor(x0 + (x1 - x0) * i / n + 0.5),
                    math.floor(y0 + (y1 - y0) * i / n + 0.5), rgb)

    def disc(self, x, y, r, rgb):
        edge = r * r + r * 0.6  # rounder than r * r at these sizes
        for j in range(-r, r + 1):
            for i in range(-r, r + 1):
                if i * i + j * j <= edge:
                    self.px(x + i, y + j, rgb)

    def width(self, s, size=1):
        """Columns that text() would cover."""
        gap = size or 1
        total = -gap
        for ch in str(s).upper():
            total += len(font.glyph(ch, size)) + gap
        return max(total, 0)

    def text(self, s, x, y, rgb, size=1, align=0):
        """Draw s with its top at y and return its width.

        size is 0 (3x5), 1 (5x7), 2 or 4. align is the part of the width that
        lies left of x: 0, 0.5 or 1.
        """
        s = str(s).upper()
        width = self.width(s, size)
        left = math.floor(x - width * align + 0.5)
        top = int(y)
        height = 7 * size if size else 5
        if left >= WIDTH or left + width <= 0 or top >= HEIGHT or top + height <= 0:
            return width
        # Bits of a column that fall on the panel.
        rows = ((1 << min(height, HEIGHT - top)) - 1) >> max(-top, 0) << max(-top, 0)
        slot = self._slot(rgb)
        bitmap = self.bitmap
        for ch in s:
            for column in font.glyph(ch, size):
                if 0 <= left < WIDTH:
                    bits = column & rows
                    at = top
                    while bits:
                        if bits & 1:
                            bitmap[left, at] = slot
                        bits >>= 1
                        at += 1
                left += 1
            left += size or 1
        return width


class Dots:
    """Moving single pixels over a still picture, without redrawing it."""

    def __init__(self):
        self.forget()

    def move(self, surface, points):
        """Take the old dots away and draw one at each (x, y, rgb)."""
        # Newest first, so that a pixel with two dots gets its own color back.
        for x, y, slot in reversed(self._covered):
            surface.poke(x, y, slot)
        self._covered = []
        for x, y, rgb in points:
            self._covered.append((x, y, surface.peek(x, y)))
            surface.px(x, y, rgb)

    def forget(self):
        """The screen has been redrawn, so there is nothing to restore."""
        self._covered = []
