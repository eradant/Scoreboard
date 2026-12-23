"""The next space station pass worth seeing, and the planets."""

import math

import gfx
import sky
import tables
import timeutil

NAME = "night_sky"
NEEDS = ()
USES = ("passes", "home")

_MIN_ELEVATION = 20  # degrees, for a pass to clear hills and trees
_DARK_AFTER = 20 * 60  # after sunset or before sunrise: the sky is dark
_LIT_UNTIL = 150 * 60  # and the station is out of the earth's shadow
_ARC = 0x24496D

_dots = gfx.Dots()
_words = gfx.Words()
_flying = False  # whether the station is drawn crossing the sky


def visible(passes, rise, set):
    """The passes [(start, minutes, max_elevation)] that can be seen: high
    enough, and highest soon after sunset or soon before sunrise.

    rise and set are one day's; sunrise and sunset move too little over the
    two days of passes to matter.
    """
    seen = []
    for start, minutes, elevation in passes:
        peak = start + minutes * 30
        if elevation >= _MIN_ELEVATION and any(
                _DARK_AFTER <= since % timeutil.DAY <= _LIT_UNTIL
                for since in (peak - set, rise - peak)):
            seen.append((start, minutes, elevation))
    return seen


def _next_pass(store, now):
    """The first visible pass not yet over, or None."""
    rise, sets = sky.sun_times(store.settings, now)
    for found in sorted(visible(store.get("passes"), rise, sets)):
        if found[0] + found[1] * 60 > now:
            return found
    return None


def _cloud_word(store, now, at):
    """(word, color) for the cloud forecast for the time at, or None."""
    if not store.expired("home", now):
        for epoch, _, _, _, _, cloud in store.get("home")["hours"]:
            if epoch <= at < epoch + 3600:
                if cloud < 30:
                    return "CLEAR", gfx.GREEN
                if cloud < 70:
                    return "PARTLY", gfx.SUN
                return "CLOUDY", gfx.DIM
    return None


def _height(x):
    """The row of the station's path at a column."""
    return math.floor(40 - 26 * math.sin((x + 14) / 156 * math.pi) + 0.5)


def draw(s, store, now):
    global _flying
    s.clear()
    _dots.forget()
    _words.clear()
    for x in range(0, gfx.WIDTH, 3):
        s.px(x, _height(x), _ARC)

    found = None
    if store.expired("passes", now):
        _words.text(s, "NO PASS DATA", 3, 45, gfx.DIM)
    else:
        found = _next_pass(store, now)
        if found is None:
            _words.text(s, "NO VISIBLE PASS", 3, 45, gfx.DIM)
    _flying = found is not None
    if found:
        start, minutes, _ = found
        _, month, day, hour, minute, weekday = timeutil.local(start)
        # "ISS" for today; another day is named in its place.
        if (month, day) == timeutil.local(now)[1:3]:
            label = "ISS"
        else:
            label = timeutil.WEEKDAYS[weekday]
            _words.text(s, "ISS PASS", 3, 2, gfx.DIM, 0)
        _words.text(s, "%s %s %s" % (label, timeutil.clock_text(hour, minute),
                             "AM" if hour < 12 else "PM"), 3, 45, gfx.WHITE)
        _words.text(s, "%d MIN" % minutes, 126, 46, gfx.ICE, 1, 1)

    # How clear it will be: at the pass, or else early this evening.
    sets = sky.sun_times(store.settings, now)[1]
    cloud = _cloud_word(store, now,
                        found[0] if found else max(now, sets + 3600))
    if cloud:
        _words.text(s, cloud[0], 126, 2, cloud[1], 0, 1)

    planets = tables.PLANETS.get(timeutil.local(now)[:2])
    if planets:
        for i, line in enumerate(planets.split("\n")):
            _words.text(s, line, 3, 53 + i * 6, gfx.SUN, 0)
    gfx.stars(s, 46, _words)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    """The station crossing the sky, its trail behind it."""
    points = []
    if _flying:
        x = (t * 13) % 150 - 10
        for back in range(9, 0, -1):
            points.append((math.floor(x - back), _height(x - back),
                           gfx.mix(gfx.ICE, 0, back / 9)))
        head, row = math.floor(x + 0.5), _height(x)
        for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
            points.append((head + dx, row + dy, gfx.WHITE))
    _dots.move(s, points, behind=True)
