"""The Rogue at Grants Pass now, running between its banks: faster when the
flow is higher."""

import math

import config
import gfx
import pictures
import rivers
import tables
import timeutil

NAME = "river_now"
NEEDS = ("river",)

# Where each fleck starts down the river, its own speed, and its place across.
_FLECKS = [(gfx.noise(i), 0.077 + gfx.noise(i + 70) * 0.066,
            gfx.noise(i + 40)) for i in range(36)]
_WORDS_END = 44  # row below the last words, where flecks need no check
_GLINTS = [gfx.eye(rgb) for rgb in (0xA9CFE6, 0xD4EEFF, 0xFFFFFF)]

_dots = gfx.Dots()
_words = gfx.Words(edge=True)
_speed = 1  # 1 at an ordinary flow


def median_cfs(month, day):
    """The median flow at Grants Pass on that date."""
    return tables.MEDIAN_CFS[sum(timeutil.MONTH_DAYS[:month - 1]) + day - 1]


def percent_of_normal(cfs, month, day):
    median = median_cfs(month, day)
    return (cfs * 100 + median // 2) // median


def _bank(k, side):
    """The column of a bank, k from 0 far off to 1 near."""
    return (74 + math.sin(k * 3.4 + 0.4) * 13 * (1 - k * 0.4)
            + side * (4 + k * k * 62 + k * 8))


def draw(s, store, now):
    global _speed
    _dots.forget()
    _words.clear()
    pictures.show(s, "river")
    data = rivers.reading(store, config.GRANTS_PASS, now)
    cfs, ft, temp_f = data["cfs"], data["ft"], data["temp_f"]
    _speed = max(0.6, min(3, math.sqrt(max(cfs or 0, 0) / 2000)))
    _words.text(s, "ROGUE AT GRANTS PASS", 3, 2, pictures.PALE, 0)
    width = _words.text(s, rivers.commas(cfs), 3, 10, pictures.icy, 2)
    _words.text(s, "CFS", 6 + width, 19, pictures.PALE, 0)
    _words.text(s, "-- FT" if ft is None else "%.1f FT" % ft, 3, 29,
                pictures.WHITE, 0)
    percent = "--"
    if cfs is not None:
        percent = percent_of_normal(cfs, *timeutil.local(now)[1:3])
        percent = "999+" if percent > 999 else "%d" % percent
    _words.text(s, percent + "% OF NORMAL", 3, 37, pictures.HOT, 0)
    _words.text(s, "--°F" if temp_f is None else "%d°F" % round(temp_f), 126,
                3, pictures.SUN, 1, 1)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    """Flecks of light coming down with the water."""
    points = []
    for start, speed, across in _FLECKS:
        k = (start + t * speed * _speed) % 1
        k *= math.sqrt(k)
        y = 34 + int(k * 30)
        left, right = _bank(k, -1) + 2, _bank(k, 1) - 2
        x = int(left + (right - left) * across)
        rgb = _GLINTS[int(k * 3)]
        for at in range(max(x, 0),
                        min(x + 1 + int(k * 5), int(right), gfx.WIDTH)):
            if y >= _WORDS_END or not _words.covers(at, y):
                points.append((at, y, rgb))
    _dots.move(s, points)
