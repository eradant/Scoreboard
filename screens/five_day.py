"""Highs, lows and snow for the next five days, one mountain at a time, each
over its own sky and a snowbank as deep as the snow to come."""

import config
import gfx
import pictures
import snow
import timeutil
from screens import right_now

NAME = "five_day"
NEEDS = ("mountains",)
STILL = True

# The columns in art/days.bin, in order; the last is an empty sky.
_KINDS = ("clear", "partly", "cloudy", "fog", "snow", "rain", "thunder")
_COLUMN = 26  # pixels wide in the file, of which 25 are shown
_FREEZING_RAIN = (56, 57, 66, 67)
_TALLEST = 10  # rows, of a snowbank
_CLOUD = 26  # snow and rain fall from this row

_turns = snow.Turns()
_dots = gfx.Dots()
_words = gfx.Words(edge=True)
_wet = []  # (left, how many drops or flakes, True for rain) of each such day


def advance(store, now):
    _turns.advance(store)


def _kind(code, high, inches):
    """The picture for a day. Rain at freezing or below would mislead, unless
    it is freezing rain."""
    kind = right_now.group(code)
    if kind == "rain" and high <= 32 and code not in _FREEZING_RAIN:
        return "snow" if inches >= 0.1 else "cloudy"
    return kind


def _skies(s, kinds):
    """The backdrop: a column of the picture for each day."""
    colors, slots = pictures.read("days")
    whole = bytearray(gfx.WIDTH * gfx.HEIGHT)
    for i, kind in enumerate(kinds):
        column = _KINDS.index(kind) if kind in _KINDS else len(_KINDS)
        source = column * _COLUMN * gfx.HEIGHT
        target = _left(i)
        for _ in range(gfx.HEIGHT):
            whole[target:target + _COLUMN - 1] = slots[source:source + _COLUMN - 1]
            source += _COLUMN
            target += gfx.WIDTH
    s.picture(colors, whole)


def _left(i):
    return int(i * 25.6)


def draw(s, store, now):
    _dots.forget()
    _words.clear()
    del _wet[:]
    key = _turns.shown(store)
    forecast = snow.forecast(store, key)
    days = []
    for ahead in range(1, 6):
        day = timeutil.local(timeutil.noon(now) + ahead * timeutil.DAY)
        inches, high, low, code = forecast.get(tuple(day[:3]), (None,) * 4)
        days.append((timeutil.WEEKDAYS[day[5]], inches, high, low,
                     _kind(code, high, inches)))
    _skies(s, [day[4] for day in days])
    scale = min(1.15, _TALLEST / max(1, max(day[1] or 0 for day in days)))
    _words.text(s, config.MOUNTAINS[key]["name"], 64, 1, pictures.ICE, 0, 0.5)
    for i, (weekday, inches, high, low, kind) in enumerate(days):
        left = _left(i)
        center = left + 12.5
        snowy = inches is not None and inches >= 0.5
        if snowy:
            for x in range(left, left + _COLUMN - 1):
                snow.bank(s, x, 62.5 - inches * scale + snow.lumps(x), each=1)
        if kind in ("snow", "rain", "thunder"):
            _wet.append((left, min(9, 3 + int(inches)), kind != "snow"))
        _words.text(s, weekday, center, 8,
                    pictures.PALE if i else pictures.WHITE, 0, 0.5)
        _words.text(s, "--" if high is None else "%d" % round(high), center, 30,
                    pictures.WHITE, 1, 0.5)
        _words.text(s, "--" if low is None else "%d" % round(low), center, 39,
                    pictures.BLUE, 0, 0.5)
        if snowy:
            _words.text(s, snow.inches(inches), center, 46, pictures.ICE, 0,
                        0.5)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    points = []
    rows = gfx.HEIGHT - _CLOUD
    for left, count, rain in _wet:
        for i in range(count):
            n = left + i
            x = left + 2 + int(gfx.noise(n) * 21)
            speed = 24 if rain else 7
            y = _CLOUD + int((gfx.noise(n + 40) * rows
                              + t * speed * (0.7 + gfx.noise(i) * 0.6)) % rows)
            for y in (y, y + 1) if rain else (y,):
                if y < gfx.HEIGHT and not _words.covers(x, y):
                    points.append((x, y,
                                   pictures.BLUE if rain else pictures.WHITE))
    _dots.move(s, points)
