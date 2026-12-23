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
    field = bytearray(gfx.WIDTH * gfx.HEIGHT)
    bands = []
    for y in range(gfx.HEIGHT):
        fade = max(0, min(_DIMMING, (abs(y - 31) - 10) / 38))
        bands.append(int(fade / _DIMMING * (_BANDS - 1) + 0.5))
    for x in range(gfx.WIDTH):
        wave = math.sin(x * 0.07)
        for y in range(gfx.HEIGHT):
            height = ((wave + math.sin(x * 0.031 + y * 0.05) * 1.5
                       + math.sin(x * 0.19 + y * 0.02) * 0.4) * 7 + 64)
            step = int(height * 0.25 % len(_COLORS) * _STEPS / len(_COLORS)
                       + 0.5)
            field[y * gfx.WIDTH + x] = 1 + bands[y] * _STEPS + step % _STEPS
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


def draw(s, store, now):
    global _field, _table
    if _field is None:
        _field, _table = _make_field(), _make_table()
    s.clear()  # the next screen's clear() takes the palette back
    _turn(s, 0)
    bitmap = s.bitmap
    at = 0
    for y in range(gfx.HEIGHT):
        for x in range(gfx.WIDTH):
            bitmap[x, y] = _field[at]
            at += 1


def tick(s, store, now, t):
    position = int(t * _STEPS_PER_SECOND * _GLIDE) % _POSITIONS
    if position != _position:
        _turn(s, position)
