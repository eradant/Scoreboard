"""The time and date over a cabin in the snow, in the light of the hour, with
the temperature if it is known."""

import math

import gfx
import pictures
import sky
import snow
import timeutil

NAME = "clock"
NEEDS = ()
USES = ("home",)

_SMOKE = [gfx.eye(rgb) for rgb in (0x9AA3B6, 0x6C7690, 0x454F6C)]

_dots = gfx.Dots()
_words = gfx.Words(edge=True)
_shown = None  # (hour, minute) on the panel
_picture = b""  # slots of the backdrop, for the rows with words

_ROWS = 53


def _light(store, now):
    """Which picture suits the sun."""
    rise, sets = sky.sun_times(store.settings, now)
    if not rise - 45 * 60 <= now < sets + 45 * 60:
        return "night"
    if now < rise + 90 * 60:
        return "morning"
    return "day" if now < sets - 75 * 60 else "evening"


def _warm(k):
    return gfx.eye(gfx.mix(0xFFFFFF, 0xFFE2A8, k))


def _write(s, store, now):
    global _shown
    _words.clear()
    _, month, day, hour, minute, weekday = timeutil.local(now)
    _shown = (hour, minute)
    _words.text(s, timeutil.clock_text(hour, minute), 64, 4, _warm, 4, 0.5)
    _words.text(s, "%s %s %d" % (timeutil.WEEKDAYS[weekday],
                                 timeutil.MONTHS[month - 1], day), 3, 36,
                pictures.WHITE, 0)
    if not store.expired("home", now):
        temp = store.get("home")["temp"]
        if temp is not None:
            _words.text(s, "%d°" % round(temp), 3, 44, pictures.SUN)


def draw(s, store, now):
    global _picture
    _dots.forget()
    colors, slots = pictures.read("clock_" + _light(store, now))
    s.picture(colors, slots)
    _picture = slots[:_ROWS * gfx.WIDTH]
    _write(s, store, now)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    if timeutil.local(now)[3:5] != _shown:
        _dots.move(s, [])
        s.load(_picture, _ROWS)
        _write(s, store, now)
    points = snow.falling(t, 18, _words)
    for i in range(7):  # out of the chimney
        up = (i / 7 + t * 0.09) % 1
        x = int(109 + math.sin(up * 7 + t * 0.4) * up * 4 + up * 5)
        y = int(41 - up * 13)
        if not _words.covers(x, y):
            points.append((x, y, _SMOKE[int(up * 3)]))
    _dots.move(s, points)
