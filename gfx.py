"""Drawing surface for the 128 x 64 panel, 3 bits per color channel.

Dimmed then turns the colors down, in the finer steps the panel has.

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

# The mockup's colors.
WHITE = 0xFFFFFF
DIM = 0x9292B6
ICE = 0x6DDBFF
BLUE = 0x2492FF
SUN = 0xFFB600
HOT = 0xFF6D24
GREEN = 0x49DB6D


def _key(rgb):
    """9-bit color key: each channel rounded to the nearest of eight levels."""
    return (((rgb >> 16 & 255) * 7 + 127) // 255 << 6
            | ((rgb >> 8 & 255) * 7 + 127) // 255 << 3
            | ((rgb & 255) * 7 + 127) // 255)


def _color(key):
    red, green, blue = ((v * 255 + 3) // 7 for v in _levels(key))
    return red << 16 | green << 8 | blue


def snap(rgb):
    """The color the panel shows for rgb."""
    return _color(_key(rgb))


_EXACT = 1 << 24  # marks a color that is not to be rounded to eight levels


def eye(rgb):
    """The color that looks on the panel as rgb looks on a computer screen.

    A panel gives light in proportion to the number, a screen far less for the
    low ones. The result keeps its exact value, for smooth shading; mix()
    colors before this, not after.
    """
    light = _EXACT
    for shift in (16, 8, 0):
        light |= int(255 * ((rgb >> shift & 255) / 255) ** 2.2 + 0.5) << shift
    return light


def mix(a, b, k):
    """The color a fraction k of the way from a to b."""
    k = max(0, min(1, k))
    mixed = 0
    for shift in (16, 8, 0):
        mixed |= int((a >> shift & 255) * (1 - k)
                     + (b >> shift & 255) * k + 0.5) << shift
    return mixed


def curve(points, x):
    """The value at x of straight lines through [(x, value)] sorted by x.

    Beyond the ends it stays at the end value.
    """
    left = points[0]
    for right in points:
        if x <= right[0]:
            if right[0] == left[0]:
                return right[1]
            k = max(0, (x - left[0]) / (right[0] - left[0]))
            return left[1] + (right[1] - left[1]) * k
        left = right
    return left[1]


def noise(n):
    """A fixed pseudo-random number from 0 to 1 for each n."""
    s = math.sin(n * 127.1 + 11.7) * 43758.5453
    return s - math.floor(s)


def flakes(t, count, rgb, height=HEIGHT, speed=9):
    """[(x, y, color)] of falling snow at t seconds; every third one white."""
    points = []
    for i in range(count):
        fall = speed * (0.6 + noise(i + 50))
        x = (noise(i) * WIDTH + math.sin(t * 0.8 + i) * 3 + WIDTH) % WIDTH
        y = (noise(i + 9) * height + t * fall) % height
        points.append((int(x), int(y), rgb if i % 3 else WHITE))
    return points


class Words:
    """Text that stars and other bright things must stay out from behind.

    With edge, the text also gets a black edge, to stand on a picture.
    """

    def __init__(self, edge=False):
        self._edge = edge
        self.clear()

    def clear(self):
        self._boxes = []  # (left, top, right, bottom), a pixel to spare

    def text(self, surface, s, x, y, rgb, size=1, align=0):
        """Surface.text, noting where it went."""
        if self._edge:
            surface.edge(s, x, y, size, align)
        width = surface.text(s, x, y, rgb, size, align)
        left = math.floor(x - width * align + 0.5)
        self._boxes.append((left - 1, y - 1, left + width + 1,
                            y + (7 * size if size else 5) + 1))
        return width

    def covers(self, x, y):
        return any(left <= x < right and top <= y < bottom
                   for left, top, right, bottom in self._boxes)


def stars(surface, count, words):
    """A fixed scattering of stars, keeping clear of the words and a pixel
    from anything else drawn."""
    for i in range(count):
        x, y = int(noise(i) * WIDTH), int(noise(i + 77) * HEIGHT)
        if not (words.covers(x, y)
                or any(surface.peek(x + dx, y + dy)
                       for dx in (-1, 0, 1) for dy in (-1, 0, 1))):
            surface.px(x, y, 0xB6B6DB if math.sin(i * 2) > 0.2 else 0x494992)


def _levels(key):
    """(red, green, blue), each 0-7, of a 9-bit color key."""
    return key >> 6, key >> 3 & 7, key & 7


class Dimmed:
    """A palette whose colors are turned down on their way to the panel.

    The panel shows 32 levels a channel. No color goes out altogether, and the
    eight levels screens draw in stay apart down to a brightness of 0.25.
    """

    def __init__(self, palette, brightness):
        self._palette = palette
        # A table, as Aurora sets 240 colors a frame.
        self._shown = bytes([0] + [
            min(31, max(1, int(v * brightness * 31 / 255 + 0.5))) << 3
            for v in range(1, 256)])

    def __setitem__(self, slot, rgb):
        shown = self._shown
        self._palette[slot] = (shown[rgb >> 16] << 16
                               | shown[rgb >> 8 & 255] << 8
                               | shown[rgb & 255])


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
        self._colors = [0]  # palette slot -> color
        self._fill(0, 0, WIDTH, HEIGHT, 0)

    def load(self, slots):
        """Set every pixel from a bytearray of palette slots, row by row."""
        bitmap = self.bitmap
        if hasattr(bitmaptools, "arrayblit"):
            # 9.1.1 requires all four corners; x2 and y2 are outside.
            bitmaptools.arrayblit(bitmap, slots, 0, 0, WIDTH, HEIGHT)
            return
        at = 0
        for y in range(HEIGHT):
            for x in range(WIDTH):
                bitmap[x, y] = slots[at]
                at += 1

    def picture(self, colors, slots):
        """Show a picture from pictures.read()."""
        self.clear()
        for color in colors:
            self.palette[len(self._colors)] = color
            self._colors.append(color)
        self.load(slots)

    def _slot(self, rgb):
        key = rgb if rgb & _EXACT else _key(rgb)
        slot = self._slots.get(key)
        if slot is None:
            color = rgb & 0xFFFFFF if rgb & _EXACT else _color(key)
            if len(self._colors) < _SLOTS:
                slot = len(self._colors)
                self._colors.append(color)
                self.palette[slot] = color
            else:
                slot = self._nearest(color)
            self._slots[key] = slot
        return slot

    def _nearest(self, color):
        wanted = tuple(color.to_bytes(3, "big"))

        def distance(slot):
            return sum((a - b) * (a - b) for a, b in
                       zip(self._colors[slot].to_bytes(3, "big"), wanted))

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
        slot = self._slot(rgb)
        for i in range(int(n) + 1):
            self.poke(math.floor(x0 + (x1 - x0) * i / n + 0.5),
                      math.floor(y0 + (y1 - y0) * i / n + 0.5), slot)

    def disc(self, x, y, r, rgb):
        """A filled circle of radius r, which need not be whole."""
        reach = math.floor(r + 0.5)  # as far as edge lets a pixel be
        edge = r * r + r * 0.6  # rounder than r * r at these sizes
        slot = self._slot(rgb)
        for j in range(-reach, reach + 1):
            for i in range(-reach, reach + 1):
                if i * i + j * j <= edge:
                    self.poke(x + i, y + j, slot)

    def width(self, s, size=1):
        """Columns that text() would cover."""
        gap = size or 1
        total = -gap
        for ch in str(s).upper():
            total += len(font.glyph(ch, size)) + gap
        return max(total, 0)

    def edge(self, s, x, y, size=1, align=0):
        """Black for a pixel all round where text() will draw the same."""
        s = str(s).upper()
        left = math.floor(x - self.width(s, size) * align + 0.5) - 1
        top = int(y) - 1
        columns = [0, 0]
        for ch in s:
            columns.extend(font.glyph(ch, size))
            columns.extend([0] * (size or 1))
        columns.append(0)
        rows = ((1 << max(0, HEIGHT - top)) - 1) >> max(-top, 0) << max(-top, 0)
        bitmap = self.bitmap
        for i in range(1, len(columns) - 1):
            at = left + i - 1
            if 0 <= at < WIDTH:
                bits = columns[i - 1] | columns[i] | columns[i + 1]
                bits = (bits | bits << 1 | bits << 2) & rows
                y = top
                while bits:
                    if bits & 1:
                        bitmap[at, y] = 0
                    bits >>= 1
                    y += 1

    def text(self, s, x, y, rgb, size=1, align=0):
        """Draw s with its top at y and return its width.

        size is 0 (3x5), 1 (5x7), 2 or 4. align is the part of the width that
        lies left of x: 0, 0.5 or 1. rgb is a color, or a function giving the
        color of a row from how far down the text it is, 0 to 1.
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
        if callable(rgb):
            slots = [self._slot(rgb(row / height)) for row in range(height)]
        else:
            slots = [self._slot(rgb)] * height
        bitmap = self.bitmap
        for ch in s:
            for column in font.glyph(ch, size):
                if 0 <= left < WIDTH:
                    bits = column & rows
                    at = top
                    while bits:
                        if bits & 1:
                            bitmap[left, at] = slots[at - top]
                        bits >>= 1
                        at += 1
                left += 1
            left += size or 1
        return width


class Dots:
    """Moving single pixels over a still picture, without redrawing it."""

    def __init__(self):
        self.forget()

    def move(self, surface, points, behind=False):
        """Take the old dots away and draw one at each (x, y, rgb).

        behind draws only where the picture is black.
        """
        # Newest first, so that a pixel with two dots gets its own color back.
        for x, y, slot in reversed(self._covered):
            surface.poke(x, y, slot)
        self._covered = []
        for x, y, rgb in points:
            under = surface.peek(x, y)
            if behind and under:
                continue
            self._covered.append((x, y, under))
            surface.px(x, y, rgb)

    def forget(self):
        """The screen has been redrawn, so there is nothing to restore."""
        self._covered = []
