"""Sunrise, sunset, day length and the moon. Needs only the clock."""

import math

import gfx
import sky
import timeutil

NAME = "sun_moon"
NEEDS = ()
STILL = True

_ARC = 0x6D6D92
_UNLIT = 0x242449
_CRATER = 0x9292B6
_LIT = 0xDBDBDB
_PINK = 0xFF4992
_MOON_X, _MOON_Y, _R = 110, 18, 11


def _on_arc(fraction):
    """Where the sun is that fraction of the way from rising to setting."""
    angle = math.pi * (1 - fraction)
    return (math.floor(45 + 38 * math.cos(angle) + 0.5),
            math.floor(45 - 36 * math.sin(angle) + 0.5))


def _moon(s, percent, waxing):
    for j in range(-_R, _R + 1):
        half = math.sqrt(_R * _R + 5 - j * j)
        edge = half * (1 - percent / 50)  # where light ends, for waxing
        for i in range(-_R, _R + 1):
            if i * i + j * j > _R * _R + 5:
                continue
            if (i if waxing else -i) < edge:
                rgb = _UNLIT
            elif (i + 4) ** 2 + (j + 3) ** 2 < 8 or (
                    (i - 4) ** 2 + (j - 4) ** 2 < 6):
                rgb = _CRATER
            else:
                rgb = _LIT
            s.px(_MOON_X + i, _MOON_Y + j, rgb)


def _time(epoch):
    return timeutil.clock_text(*timeutil.local(epoch)[3:5])


def draw(s, store, now):
    s.clear()
    rise, sets = sky.sun_times(store.settings, now)
    s.rect(0, 46, 90, 1, 0x926D24)
    s.rect(0, 47, 90, 1, 0x492400)
    for i in range(31):
        x, y = _on_arc(i / 30)
        s.px(x, y, _ARC)
    if rise <= now <= sets:
        x, y = _on_arc((now - rise) / (sets - rise))
        s.disc(x, y, 4, gfx.SUN)
        s.rect(0, 48, 90, 3, 0)
    s.text(_time(rise), 2, 54, gfx.HOT)
    s.text(_time(sets), 88, 54, _PINK, 1, 1)
    minutes = (sets - rise + 30) // 60
    s.text("%dH %02dM" % (minutes // 60, minutes % 60), 45, 34, gfx.WHITE,
           0, 0.5)
    percent, waxing = timeutil.moon(now)
    _moon(s, percent, waxing)
    s.text("%d%%" % percent, _MOON_X, 35, gfx.WHITE, 1, 0.5)
    s.text("WAXING" if waxing else "WANING", _MOON_X, 48, gfx.DIM, 0, 0.5)


def tick(s, store, now, t):
    pass
