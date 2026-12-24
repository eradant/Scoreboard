"""Water in the snow compared with normal for the date, as banks of snow that
reach the dashed line when it is a normal year."""

import gfx
import pictures
import snow

NAME = "snowpack"
NEEDS = ("snotel",)
STILL = True

# Shasta's station gives a depth only, so it has no normal to compare with.
_STATIONS = (("ashland", "ASHLAND"), ("diamond", "DIAMOND LK"),
             ("bachelor", "BACHELOR"))
_WIDE, _TALL = 42, 60  # the snowbank in art/bank.bin, after the backdrop
_SURFACE = 17  # the row of it where the snow starts
_CLEAR = 255  # what it has where the backdrop shows
_NORMAL = 24  # the row of the dashed line
_FULL = 38  # rows of snow that reach it
_MOST = 43  # rows, all that the picture has

_dots = gfx.Dots()
_words = gfx.Words(edge=True)


def _percent(reading, now):
    """Percent of the median, or None if that cannot be said."""
    if (reading is None or reading["swe"] is None or not reading["median"]
            or not snow.current(reading["swe_date"], now)):
        return None
    return int(reading["swe"] * 100 / reading["median"] + 0.5)


def _bank(whole, slots, left, percent):
    """Stand the snowbank in the picture, sunk to show only so much of it."""
    down = gfx.HEIGHT - 2 - _SURFACE - int(min(percent * _FULL / 100, _MOST))
    at = gfx.WIDTH * gfx.HEIGHT
    for y in range(down, min(gfx.HEIGHT, down + _TALL)):
        for x in range(left, left + _WIDE):
            slot = slots[at]
            if slot != _CLEAR:
                whole[y * gfx.WIDTH + x] = slot
            at += 1


def draw(s, store, now):
    _dots.forget()
    _words.clear()
    data = store.get("snotel")
    percents = [_percent(data.get(key), now) for key, _ in _STATIONS]
    colors, slots = pictures.read("bank")
    whole = bytearray(slots[:gfx.WIDTH * gfx.HEIGHT])
    for i, percent in enumerate(percents):
        if percent is not None:
            _bank(whole, slots, i * 43, percent)
    s.picture(colors, whole)
    for i, ((_, name), percent) in enumerate(zip(_STATIONS, percents)):
        left = i * 43
        if i:
            s.rect(left - 1, 0, 1, gfx.HEIGHT, 0)
        for x in range(left + 1, left + 41, 4):
            s.rect(x, _NORMAL, 2, 1, pictures.SUN)
        _words.text(s, name, left + 21, 2, pictures.WHITE, 0, 0.5)
        _words.text(s, "NORMAL", left + 21, 16, pictures.SUN, 0, 0.5)
        color = (pictures.PALE if percent is None
                 else pictures.RED if percent < 40
                 else pictures.HOT if percent < 50
                 else pictures.SUN if percent < 90 else pictures.GREEN)
        _words.text(s, "--" if percent is None else "%d%%" % percent, left + 3,
                    27, color)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    _dots.move(s, snow.falling(t, 14, _words))
