"""Sunrise, sunset, day length and the moon. Needs only the clock."""

import math

import gfx
import pictures
import sky
import timeutil

NAME = "sun_moon"
NEEDS = ()
STILL = True

_UNLIT = gfx.eye(0x141826)
_CORE = gfx.eye(0xFFF3B8)
_MOON_X, _MOON_Y, _R = 109, 19, 13  # where the picture has a full moon

_words = gfx.Words(edge=True)


def _on_arc(fraction):
    """Where the sun is that fraction of the way from rising to setting."""
    angle = math.pi * (1 - fraction)
    return (math.floor(42 + 36 * math.cos(angle) + 0.5),
            math.floor(47 - 37 * math.sin(angle) + 0.5))


def _shadow(s, percent, waxing):
    """Cover the part of the full moon that is not lit."""
    for j in range(-_R - 1, _R + 1):
        reach = (_R + 0.5) ** 2 - (j + 0.5) ** 2
        if reach <= 0:
            continue
        half = math.sqrt(reach)
        edge = half * (1 - percent / 50)  # where light ends, for waxing
        for i in range(math.floor(-half), math.ceil(half)):
            if (i + 0.5 if waxing else -i - 0.5) < edge:
                s.px(_MOON_X + i, _MOON_Y + j, _UNLIT)


def _phase(percent, waxing):
    if percent >= 99:
        return "FULL MOON"
    if percent <= 1:
        return "NEW MOON"
    return "%d%% %s" % (percent, "WAXING" if waxing else "WANING")


def _time(epoch):
    return timeutil.clock_text(*timeutil.local(epoch)[3:5])


def draw(s, store, now):
    _words.clear()
    pictures.show(s, "sun_moon")
    rise, sets = sky.sun_times(store.settings, now)
    percent, waxing = timeutil.moon(now)
    _shadow(s, percent, waxing)
    if rise <= now <= sets:
        x, y = _on_arc((now - rise) / (sets - rise))
        s.disc(x, y, 4, pictures.SUN)
        s.disc(x - 1, y - 1, 2, _CORE)
    minutes = (sets - rise + 30) // 60
    _words.text(s, "%dH %02dM" % (minutes // 60, minutes % 60), 42, 28,
                pictures.WHITE, 0, 0.5)
    _words.text(s, _time(rise), 3, 54, pictures.SUN)
    _words.text(s, _time(sets), 80, 54, pictures.PINK, 1, 1)
    _words.text(s, _phase(percent, waxing), 126, 56, pictures.PALE, 0, 1)


def tick(s, store, now, t):
    pass
