"""Curtains of light over the whole panel; DOWN switches to it.

The bitmap is filled once with a color step and a brightness band for every
pixel. After that only the palette turns, which is quick enough to be smooth.
"""

import math

import gfx

NAME = "aurora"
NEEDS = ()

_COLORS = (0x000024, 0x002449, 0x00496D, 0x006D6D, 0x00B66D, 0x49FF92,
           0x24DB92, 0x00926D, 0x244992, 0x6D2492, 0x49246D, 0x240049)
_EDGE = 0x000024  # what the top and bottom fade to
_STEPS = 48  # color steps around the cycle of colors
_BANDS = 5  # brightness, from the middle rows to the edges
_DIMMING = 0.58  # how far the outermost band has faded
_STEPS_PER_SECOND = 4.4
_GLIDE = 8  # positions from one color step to the next
_POSITIONS = _STEPS * _GLIDE

_field = None  # palette slot of every pixel, worked out once
_table = None  # for each band, the color at every position round the cycle
_position = None  # how far the palette has turned


def _make_field():
    """The mockup's sum of three waves, as a color step for every pixel.

    Two of the waves run on x and y together. sin(a + b) is split into
    sin a cos b + cos a sin b, so that no pixel needs a sine of its own.
    """
    field = bytearray(gfx.WIDTH * gfx.HEIGHT)
    columns = []
    for x in range(gfx.WIDTH):
        wide, fine = x * 0.031, x * 0.19
        columns.append((math.sin(x * 0.07) * 7 + 64,
                        math.sin(wide) * 10.5, math.cos(wide) * 10.5,
                        math.sin(fine) * 2.8, math.cos(fine) * 2.8))
    for y in range(gfx.HEIGHT):
        fade = max(0, min(_DIMMING, (abs(y - 31) - 10) / 38))
        first = 1 + int(fade / _DIMMING * (_BANDS - 1) + 0.5) * _STEPS
        sin_wide, cos_wide = math.sin(y * 0.05), math.cos(y * 0.05)
        sin_fine, cos_fine = math.sin(y * 0.02), math.cos(y * 0.02)
        at = y * gfx.WIDTH
        for base, s1, c1, s2, c2 in columns:
            height = (base + s1 * cos_wide + c1 * sin_wide
                      + s2 * cos_fine + c2 * sin_fine)
            # A quarter of the height picks among the colors, 4 steps each.
            field[at] = first + int(height % _STEPS + 0.5) % _STEPS
            at += 1
    return field


def _make_table():
    cycle = []
    for position in range(_POSITIONS):
        at = position * len(_COLORS) / _POSITIONS
        k = int(at)
        cycle.append(gfx.mix(_COLORS[k], _COLORS[(k + 1) % len(_COLORS)],
                             at - k))
    return [[gfx.snap(gfx.mix(rgb, _EDGE, _DIMMING * band / (_BANDS - 1)))
             for rgb in cycle] for band in range(_BANDS)]


def _turn(s, position):
    """Give each step's slot the color that position brings to it."""
    global _position
    _position = position
    palette = s.palette
    slot = 1
    for colors in _table:
        for at in range(position, position + _POSITIONS, _GLIDE):
            palette[slot] = colors[at % _POSITIONS]
            slot += 1


def prepare():
    """Work out the field and colors, once; it takes over a second."""
    global _field, _table
    if _field is None:
        _field, _table = _make_field(), _make_table()


def draw(s, store, now):
    prepare()
    s.clear()  # the next screen's clear() takes the palette back
    _turn(s, 0)
    s.load(_field)


def tick(s, store, now, t):
    position = int(t * _STEPS_PER_SECOND * _GLIDE) % _POSITIONS
    if position != _position:
        _turn(s, position)
