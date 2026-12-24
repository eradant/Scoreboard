"""The air quality index, over a view that smoke closes in on as it rises."""

import math

import config
import gfx
import pictures

NAME = "smoke"
NEEDS = ("air",)
STILL = True

# (highest index, words, color) of each of the six official categories.
_CATEGORIES = (
    (50, "GOOD", gfx.GREEN),
    (config.SMOKE_AQI, "MODERATE", 0xFFDB00),
    (150, "UNHEALTHY FOR SOME", 0xFF6D00),
    (200, "UNHEALTHY", 0xFF2424),
    (300, "VERY UNHEALTHY", 0x9224B6),
    # The official maroon is too dim to read, so this is a brighter one.
    (500, "HAZARDOUS", 0xB60049),
)
_VIEWS = 4  # art/air_0.bin, clear, to art/air_3.bin, thick smoke
_HAZE = [gfx.eye(rgb) for rgb in (0x8FA7B8, 0xB08A5C, 0x8A5230)]

_dots = gfx.Dots()
_words = gfx.Words(edge=True)
_view = 0


def _index(aqi):
    for i, (top, _, _) in enumerate(_CATEGORIES):
        if aqi <= top:
            return i
    return len(_CATEGORIES) - 1


def category(aqi):
    """(words, color) for an air quality index."""
    return _CATEGORIES[_index(aqi)][1:]


def draw(s, store, now):
    global _view
    _dots.forget()
    _words.clear()
    aqi = store.get("air")["aqi"]
    _view = min(_index(aqi), _VIEWS - 1)
    pictures.show(s, "air_%d" % _view)
    words, color = category(aqi)
    _words.text(s, "AIR QUALITY", 3, 2, pictures.PALE, 0)
    _words.text(s, aqi, 3, 10, color, 4)
    _words.text(s, words, 3, 43, pictures.WHITE)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    """Haze drifting by, once there is any."""
    points = []
    for i in range(14 * _view):
        x = int((gfx.noise(i) * 150 + t * (3 + gfx.noise(i + 60) * 3)) % 150) - 10
        y = int(24 + gfx.noise(i + 30) * 28 + math.sin(t * 0.5 + i) * 1.5)
        if 0 <= x < gfx.WIDTH and not _words.covers(x, y):
            points.append((x, y, _HAZE[_view - 1]))
    _dots.move(s, points)
