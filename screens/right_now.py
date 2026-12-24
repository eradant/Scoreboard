"""Temperature now, today's high and low, over the valley in that weather."""

import math

import gfx
import pictures
import sky
import snow

NAME = "right_now"
NEEDS = ("home",)

_COMPASS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
# WMO weather code -> (icon group, words). At most 20 characters fit.
_WEATHER = {
    0: ("clear", "CLEAR"), 1: ("clear", "MOSTLY CLEAR"),
    2: ("partly", "PARTLY CLOUDY"), 3: ("cloudy", "CLOUDY"),
    45: ("fog", "FOG"), 48: ("fog", "FREEZING FOG"),
    51: ("rain", "LIGHT DRIZZLE"), 53: ("rain", "DRIZZLE"),
    55: ("rain", "HEAVY DRIZZLE"), 56: ("rain", "FREEZING DRIZZLE"),
    57: ("rain", "FREEZING DRIZZLE"), 61: ("rain", "LIGHT RAIN"),
    63: ("rain", "RAIN"), 65: ("rain", "HEAVY RAIN"),
    66: ("rain", "FREEZING RAIN"), 67: ("rain", "FREEZING RAIN"),
    71: ("snow", "LIGHT SNOW"), 73: ("snow", "SNOW"),
    75: ("snow", "HEAVY SNOW"), 77: ("snow", "SNOW GRAINS"),
    80: ("rain", "LIGHT SHOWERS"), 81: ("rain", "SHOWERS"),
    82: ("rain", "HEAVY SHOWERS"), 85: ("snow", "SNOW SHOWERS"),
    86: ("snow", "HEAVY SNOW SHOWERS"), 95: ("thunder", "THUNDERSTORM"),
    96: ("thunder", "THUNDER AND HAIL"), 99: ("thunder", "THUNDER AND HAIL"),
}

_dots = gfx.Dots()
_words = gfx.Words(edge=True)
_weather = (None, False)  # what is drawn: the group, and whether at night


def group(code):
    """The icon group of a WMO weather code, or None if it is not known."""
    return _WEATHER.get(code, (None, None))[0]


def _night(store, now):
    rise, sets = sky.sun_times(store.settings, now)
    return not rise <= now < sets


_BOLT = ((0, 0), (-1, 1), (-1, 2), (-2, 3), (-3, 4), (0, 4), (-1, 5), (-1, 6),
         (-2, 7), (-3, 8), (-3, 9), (-4, 10))
_STARS = ((62, 6), (78, 28), (99, 8), (104, 24), (118, 20), (70, 17))


def _motion(kind, night, t):
    """[(x, y, color)] of the weather at t seconds."""
    if kind == "snow":
        return snow.falling(t, 34, _words)
    points = []
    if kind in ("rain", "thunder"):
        points = pictures.rain(t, 26)
    if kind == "thunder" and t % 3.1 < 0.35:
        left = 66 + int(t / 3.1) * 23 % 52
        for x, y in _BOLT:
            points.append((left + x, 14 + y, pictures.WHITE))
            points.append((left + x + 1, 14 + y, pictures.SUN))
    if kind == "clear" and night:
        points = [(x, y, pictures.WHITE) for i, (x, y) in enumerate(_STARS)
                  if math.sin(t * 2 + i * 2) > -0.3]
    return [point for point in points
            if not _words.covers(point[0], point[1])]


def _whole(value):
    return "--" if value is None else "%d" % round(value)


def draw(s, store, now):
    global _weather
    _dots.forget()
    _words.clear()
    data = store.get("home")
    night = _night(store, now)
    _weather = (group(data["code"]), night)
    pictures.show(s, "now_%s%s" % (_weather[0] or "cloudy",
                                   "_night" if night else ""))
    _words.text(s, "HI " + _whole(data["hi"]), 126, 3, pictures.HOT, 0, 1)
    _words.text(s, "LO " + _whole(data["lo"]), 126, 11, pictures.BLUE, 0, 1)
    _words.text(s, _whole(data["temp"]) + "°", 4, 4, pictures.WHITE, 4)
    _words.text(s, _WEATHER.get(data["code"], (None, "--"))[1], 4, 43,
                pictures.WHITE)
    direction = data["wind_dir"]
    compass = ("" if direction is None
               else _COMPASS[int((direction + 22.5) // 45) % 8])
    _words.text(s, "FEELS %s°   WIND %s %s"
                % (_whole(data["feels"]), _whole(data["wind_mph"]), compass),
                4, 55, pictures.PALE, 0)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    _dots.move(s, _motion(_weather[0], _weather[1], t))
