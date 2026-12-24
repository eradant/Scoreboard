"""The next 24 hours at home: the temperature as a skyline under the sky of each
hour, with rain or snow falling in the hours that expect it."""

import math

import gfx
import pictures
import sky
import snow
import timeutil

NAME = "next_24"
NEEDS = ("home",)

_TOP = 18  # row of the highest temperature
_BOTTOM = 46  # row of the lowest
_MIN_SPAN = 12  # degrees, so that a steady day looks steady
_ART_RISE, _ART_SET = 7.5, 16.9  # hours, where art/day.bin has them
_COLORS = ((36, 0x3F8CFF), (41, 0x46C8D8), (45, 0xFFC42E), (50, 0xFF7A30))
_FADE = 12  # rows, from the skyline down to the dark
_DROPS = 34

_dots = gfx.Dots()
_words = gfx.Words(edge=True)
_wet = {}  # hour ahead -> True for snow, False for rain
_surface = {}  # column -> row of the skyline


def _column(hour):
    return hour * (gfx.WIDTH - 1) / 24


def _tint(temp):
    """The color of a temperature: cold blue to hot orange."""
    for (low, a), (high, b) in zip(_COLORS, _COLORS[1:]):
        if temp <= high:
            return gfx.mix(a, b, (temp - low) / (high - low))
    return _COLORS[-1][1]


def _sky(s, store, now, start):
    """The backdrop: each column the sky at its own hour."""
    rise, sets = [sum(part / unit for part, unit in
                      zip(timeutil.local(epoch)[3:5], (1, 60)))
                  for epoch in sky.sun_times(store.settings, now)]
    marks = ((0, 0), (rise, _ART_RISE), (sets, _ART_SET), (24, 24))
    first = timeutil.local(start)[3]
    colors, slots = pictures.read("day")
    whole = bytearray(len(slots))
    for x in range(gfx.WIDTH):
        hour = gfx.curve(marks, (first + x / _column(1)) % 24)
        source = min(gfx.WIDTH - 1, int(hour / 24 * gfx.WIDTH))
        for at in range(0, 50 * gfx.WIDTH, gfx.WIDTH):
            whole[at + x] = slots[at + source]
    s.picture(colors, whole)
    for hour, y, radius, rgb in (((rise + sets) / 2, 14, 4, pictures.SUN),
                                 (0, 14, 4, pictures.WHITE)):
        x = _column((hour - first) % 24)
        if 8 < x < gfx.WIDTH - 8:
            s.disc(x, y, radius, rgb)


def _skyline(s, points):
    temps = [temp for _, temp in points]
    high, low = max(temps), min(temps)
    span = max(high - low, _MIN_SPAN)
    middle = (high + low) / 2
    shades = {}
    # It runs to the panel's edges only if the hours reach them.
    first = 0 if points[0][0] <= _column(0) else int(points[0][0])
    last = (gfx.WIDTH - 1 if points[-1][0] >= _column(23)
            else int(points[-1][0]))
    for x in range(first, last + 1):
        temp = gfx.curve(points, x)
        y = math.floor((_TOP + _BOTTOM) / 2 + 0.5
                       - (temp - middle) / span * (_BOTTOM - _TOP))
        _surface[x] = y
        step = int(max(34, min(52, temp)) / 2)
        if step not in shades:
            tint = _tint(step * 2)
            shades[step] = [gfx.eye(tint)] + [
                gfx.eye(gfx.mix(tint, 0, 0.45 + 0.4 * k / 5))
                for k in range(6)]
        line, *fill = shades[step]
        s.rect(x, y, 1, 2, line)
        for k, rgb in enumerate(fill):
            s.rect(x, y + 2 + k * _FADE // 6, 1, _FADE // 6, rgb)
        s.rect(x, y + 2 + _FADE, 1, gfx.HEIGHT, 0)


def draw(s, store, now):
    _dots.forget()
    _words.clear()
    _wet.clear()
    _surface.clear()
    start = now - now % 3600  # this hour; older data has hours already past
    hours = [((epoch - start) // 3600, temp, snow_in, rain_in)
             for epoch, temp, snow_in, rain_in, _, _
             in store.get("home")["hours"]
             if start <= epoch < start + timeutil.DAY]
    _sky(s, store, now, start)
    if hours:
        _skyline(s, [(_column(hour), temp) for hour, temp, _, _ in hours])
    for hour, _, snow_in, rain_in in hours:
        if snow_in > 0 or rain_in > 0:
            _wet[hour] = snow_in > 0
    temps = [hour[1] for hour in hours]
    _words.text(s, "HI %d°" % round(max(temps)) if temps else "HI --", 3, 2,
                pictures.HOT, 0)
    _words.text(s, "LO %d°" % round(min(temps)) if temps else "LO --", 126, 2,
                pictures.ICE, 0, 1)
    total = sum(hour[2] for hour in hours)
    if total >= 0.5:
        _words.text(s, "SNOW " + snow.inches(total), 64, 2, pictures.WHITE, 0,
                    0.5)
    if hours:
        for hour, label, align in (
                (0, "NOW", 0), (6, None, 0.5), (12, None, 0.5),
                (18, None, 0.5)):
            _words.text(s, label or timeutil.hour_label(start + hour * 3600),
                        max(2, round(_column(hour))), 57, pictures.PALE, 0,
                        align)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    """Rain or snow down to the skyline, in the wet hours only."""
    points = []
    if _wet:
        for i in range(_DROPS):
            x = int(gfx.noise(i) * gfx.WIDTH)
            snowing = _wet.get(int(x / _column(1)))
            if snowing is None or x not in _surface:
                continue
            rows = _surface[x] - 9
            y = 8 + int((gfx.noise(i + 9) * rows
                         + t * (8 if snowing else 40)
                         * (0.7 + gfx.noise(i + 50) * 0.6)) % rows)
            if snowing:
                points.append((x, y, pictures.WHITE))
            else:
                points += ((x, y, pictures.BLUE), (x, y - 1, pictures.BLUE))
    _dots.move(s, [point for point in points
                   if not _words.covers(point[0], point[1])])
