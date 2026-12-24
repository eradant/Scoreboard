"""Painted backdrops, made by tools/make_art.mjs and kept in art/.

A file is a count of colors, 3 bytes for each color, then a byte for every
pixel, row by row: 0 for black or 1 for the first color, and so on. Most are the
size of the panel; the screens that use the others know their shape.
"""

import gfx

# Text and small things on a picture, as they look on a computer screen.
WHITE = gfx.eye(0xFFFFFF)
PALE = gfx.eye(0xB4BFD6)
ICE = gfx.eye(0x7FE0FF)
BLUE = gfx.eye(0x58A6FF)
SUN = gfx.eye(0xFFC42E)
HOT = gfx.eye(0xFF8038)
RED = gfx.eye(0xFF4A3D)
GREEN = gfx.eye(0x5FE88A)
PINK = gfx.eye(0xFF6FA8)
_RAIN = gfx.eye(0x86AACC)

_FOLDER = __file__.rsplit("/", 1)[0] + "/art/" if "/" in __file__ else "art/"


def read(name):
    """(colors, slots): a list of 0xRRGGBB and a bytes of palette slots."""
    with open(_FOLDER + name + ".bin", "rb") as f:
        count = f.read(1)[0]
        raw = f.read(count * 3)
        slots = f.read()
    return ([raw[i] << 16 | raw[i + 1] << 8 | raw[i + 2]
             for i in range(0, len(raw), 3)], slots)


def show(surface, name):
    surface.picture(*read(name))


def icy(k):
    """White at the top of a big figure, turning to ice further down."""
    return gfx.eye(gfx.mix(0xFFFFFF, 0x7FE0FF, k * 1.3))


def rain(t, count, top=8, speed=46):
    """[(x, y, color)] of falling rain, two rows to a drop."""
    points = []
    rows = gfx.HEIGHT - top
    for i in range(count):
        down = (gfx.noise(i + 9) * rows + t * speed * (1 + gfx.noise(i + 50) * 0.4)) % rows
        x = int(gfx.noise(i) * gfx.WIDTH - down * 0.07) % gfx.WIDTH
        y = top + int(down)
        points.append((x, y, _RAIN))
        points.append((x, min(y + 1, gfx.HEIGHT - 1), _RAIN))
    return points
