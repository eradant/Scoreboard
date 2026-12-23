"""Highs, lows and snow for the next five days, one mountain at a time."""

import math

import config
import gfx
import snow
import timeutil
from screens import right_now

NAME = "five_day"
NEEDS = ("mountains",)
STILL = True

_GRAY_CLOUD = 0xB6B6DB
_RULE = 0x242424
_FREEZING_RAIN = (56, 57, 66, 67)

_turns = snow.Turns()


def advance(store, now):
    _turns.advance(store)


def _icon(s, kind, x, y):
    """A 16 x 16 picture of one of right_now's weather groups."""
    if kind == "clear":
        s.disc(x + 7, y + 7, 4, gfx.SUN)
        for i in range(8):
            angle = i * math.pi / 4
            s.px(math.floor(x + 7.5 + math.cos(angle) * 7),
                 math.floor(y + 7.5 + math.sin(angle) * 7), gfx.SUN)
        return
    if kind is None:
        return
    if kind == "partly":
        s.disc(x + 11, y + 4, 3, gfx.SUN)
    color = _GRAY_CLOUD if kind in ("snow", "rain", "thunder") else gfx.WHITE
    s.disc(x + 4, y + 7, 2, color)
    s.disc(x + 8, y + 5, 3, color)
    s.disc(x + 12, y + 7, 2, color)
    s.rect(x + 3, y + 7, 10, 3, color)
    if kind in ("snow", "rain"):
        for i in range(4):
            s.rect(x + 3 + i * 3, y + 11 + i * 2 % 5, 1,
                   2 if kind == "rain" else 1,
                   gfx.BLUE if kind == "rain" else gfx.ICE)
    elif kind == "thunder":
        s.line(x + 9, y + 10, x + 6, y + 12, gfx.SUN)
        s.line(x + 6, y + 12, x + 9, y + 12, gfx.SUN)
        s.line(x + 9, y + 12, x + 6, y + 15, gfx.SUN)
    elif kind == "fog":
        for row in (11, 13):
            s.rect(x + 3, y + row, 10, 1, _GRAY_CLOUD)


def _kind(code, high, inches):
    """The picture for a day. Rain at freezing or below would mislead, unless
    it is freezing rain."""
    kind = right_now.group(code)
    if kind == "rain" and high <= 32 and code not in _FREEZING_RAIN:
        return "snow" if inches >= 0.1 else "cloudy"
    return kind


def draw(s, store, now):
    s.clear()
    key = _turns.shown(store)
    s.text(config.MOUNTAINS[key]["name"], 64, 1, gfx.ICE, 0, 0.5)
    days = snow.forecast(store, key)
    for i in range(5):
        noon = timeutil.noon(now) + (i + 1) * timeutil.DAY
        date, weekday = timeutil.local(noon)[:3], timeutil.local(noon)[5]
        center = 13 + i * 25.5
        s.text(timeutil.WEEKDAYS[weekday], center, 9,
               gfx.DIM if i else gfx.WHITE, 0, 0.5)
        inches, high, low, code = days.get(date, (None,) * 4)
        _icon(s, _kind(code, high, inches), math.floor(center - 7.5), 15)
        s.text("--" if high is None else "%d" % round(high), center, 35,
               gfx.WHITE, 1, 0.5)
        s.text("--" if low is None else "%d" % round(low), center, 45,
               gfx.BLUE, 1, 0.5)
        if inches is not None and inches >= 0.5:
            s.text(snow.inches(inches), center, 56, gfx.ICE, 0, 0.5)
        if i < 4:
            s.rect(math.floor(center + 12.5), 9, 1, 52, _RULE)


def tick(s, store, now, t):
    pass
