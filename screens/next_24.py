"""The next 24 hours at home: a temperature curve over hourly snowfall."""

import math

import gfx
import timeutil

NAME = "next_24"
NEEDS = ("home",)

_HOT_FILL = 0x6D2424
_DARK = 0x000024
_TOP = 16  # row of the highest temperature
_BOTTOM = 42  # row of the lowest
_MIN_SPAN = 12  # degrees, so that a steady day looks steady
_BAR_TOP = 10  # rows, for an inch and a quarter in an hour or more


def _bands():
    """[(how far down the fill a color starts, color)], to draw it in blocks."""
    bands = []
    for i in range(32):
        rgb = gfx.snap(gfx.mix(_HOT_FILL, _DARK, i / 32))
        if not bands or bands[-1][1] != rgb:
            bands.append((i / 32, rgb))
    return bands


_FILL = _bands()
_dots = gfx.Dots()
_curve = None  # ([(x, temp)], temp -> row, first column, last column)


def _column(hour):
    """The middle of an hour's snow bar."""
    return 6 + 5 * hour


def _chart(s, points):
    global _curve
    temps = [temp for _, temp in points]
    high, low = max(temps), min(temps)
    span = max(high - low, _MIN_SPAN)
    middle = (high + low) / 2

    def row(temp):
        return math.floor((_TOP + _BOTTOM) / 2 + 0.5
                          - (temp - middle) / span * (_BOTTOM - _TOP))

    # The curve runs to the panel's edges only if the hours reach them.
    first, last = points[0][0], points[-1][0]
    first = 0 if first <= _column(0) else int(first)
    last = gfx.WIDTH - 1 if last >= _column(23) else int(last)
    _curve = (points, row, first, last)
    for x in range(first, last + 1):
        temp = gfx.curve(points, x)
        y = row(temp)
        height = _BOTTOM + 4 - y  # the fill fades out at this many rows
        for i, (start, rgb) in enumerate(_FILL):
            end = _FILL[i + 1][0] if i + 1 < len(_FILL) else 1
            top = max(y + 2, y + int(start * height + 0.5))
            bottom = min(_BOTTOM + 3, y + int(end * height + 0.5))
            if top < bottom:
                s.rect(x, top, 1, bottom - top, rgb)
        # Blue when cold, gold when mild, whatever the day's own range.
        s.rect(x, y, 1, 2, gfx.mix(gfx.BLUE, gfx.SUN, (temp - 21) / 17))


def _hour_label(epoch):
    hour = timeutil.local(epoch)[3]
    return "%d%s" % (hour % 12 or 12, "A" if hour < 12 else "P")


def draw(s, store, now):
    global _curve
    s.clear()
    _dots.forget()
    _curve = None
    start = now - now % 3600  # this hour; older data has hours already past
    hours = [((epoch - start) // 3600, temp, snow_in)
             for epoch, temp, snow_in, _, _, _ in store.get("home")["hours"]
             if start <= epoch < start + timeutil.DAY]
    temps = [temp for _, temp, _ in hours]
    s.text("NEXT 24H", 2, 2, gfx.WHITE, 0)
    s.text("HI %d°" % round(max(temps)) if temps else "HI --", 126, 2,
           gfx.HOT, 0, 1)
    s.text("LO %d°" % round(min(temps)) if temps else "LO --", 126, 9,
           gfx.BLUE, 0, 1)
    if not hours:
        return
    _chart(s, [(_column(hour), temp) for hour, temp, _ in hours])
    for hour, _, snow_in in hours:
        if snow_in > 0:
            rows = min(_BAR_TOP, math.ceil(snow_in * 8))
            s.rect(_column(hour) - 2, 55 - rows, 4, rows, gfx.ICE)
    s.text("NOW", 2, 58, gfx.DIM, 0)
    for hour in (6, 12, 18):
        s.text(_hour_label(start + hour * 3600), _column(hour), 58, gfx.DIM,
               0, 0.5)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    """A dot running along the curve."""
    points = []
    if _curve:
        curve, row, first, last = _curve
        x = 1 + int(t * 12) % 126
        if first <= x <= last:
            points.append((x, row(gfx.curve(curve, x)), gfx.WHITE))
    _dots.move(s, points)
