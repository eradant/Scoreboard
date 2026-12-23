"""Temperature now, today's high and low, and the sky, with a moving icon."""

import math

import gfx
import timeutil

NAME = "right_now"
NEEDS = ("home",)

_CLOUD = 0xB6B6DB
_DARK_CLOUD = 0x6D6D92
_MOON = 0xDBDBDB
_RULE = 0x242449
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
_icon = (None, False)  # (group, night) on the panel


def group(code):
    """The icon group of a WMO weather code, or None if it is not known."""
    return _WEATHER.get(code, (None, None))[0]


def _night(store, now):
    try:
        lat = float(store.settings["HOME_LAT"])
        lon = float(store.settings["HOME_LON"])
    except (KeyError, ValueError):
        return not 7 <= timeutil.local(now)[3] < 18
    rise, sets = timeutil.sun(*(timeutil.local(now)[:3] + (lat, lon)))
    return not rise <= now < sets


def _cloud(s, x, y, rgb):
    s.disc(x + 5, y + 6, 4, rgb)
    s.disc(x + 11, y + 4, 5, rgb)
    s.disc(x + 17, y + 6, 4, rgb)
    s.rect(x + 4, y + 6, 15, 5, rgb)


def _moon(s, x, y, r):
    s.disc(x, y, r, _MOON)
    s.disc(x + r // 2, y - r // 3, r - 1, 0)


def _picture(s, kind, night):
    """The part of the icon that does not move."""
    if kind == "clear":
        if night:
            _moon(s, 17, 20, 9)
        else:
            s.disc(17, 20, 7, gfx.SUN)
    elif kind == "partly":
        if night:
            _moon(s, 24, 11, 7)
        else:
            s.disc(22, 12, 6, gfx.SUN)
        _cloud(s, 4, 16, _CLOUD)
    elif kind == "cloudy":
        _cloud(s, 11, 7, _DARK_CLOUD)
        _cloud(s, 3, 17, _CLOUD)
    elif kind == "fog":
        _cloud(s, 5, 8, _DARK_CLOUD)
    elif kind is not None:
        _cloud(s, 5, 8, _CLOUD if kind == "snow" else _DARK_CLOUD)


def _motion(kind, night, t):
    """[(x, y, color)] of the moving part of the icon at t seconds."""
    points = []
    if kind == "snow":
        for i in range(7):
            points.append((8 + i * 3, 21 + int((t * 7 + i * 5) % 14),
                           gfx.ICE if i % 2 else gfx.WHITE))
    elif kind == "rain":
        for i in range(7):
            y = 21 + int((t * 16 + i * 5) % 14)
            points.append((8 + i * 3, y, gfx.BLUE))
            points.append((8 + i * 3, y + 1, gfx.ICE))
    elif kind == "fog":
        for row in range(3):
            left = 3 + int((t * (3 + row) + row * 5) % 9)
            for i in range(20):
                points.append((left + i, 23 + row * 5, _CLOUD))
    elif kind == "thunder":
        if t % 1.6 < 1.0:
            for x, y in ((18, 20), (17, 21), (16, 22), (15, 23), (14, 24),
                         (15, 24), (16, 24), (17, 24), (16, 25), (15, 26),
                         (14, 27), (13, 28), (12, 29)):
                points.append((x, y, gfx.SUN))
                points.append((x + 1, y, gfx.SUN))
        for i in range(4):
            points.append((6 + i * 7, 22 + int((t * 16 + i * 5) % 14),
                           gfx.BLUE))
    elif kind == "clear" and night:
        for i, (x, y) in enumerate(((4, 9), (30, 13), (6, 30), (29, 31))):
            if math.sin(t * 2 + i * 2) > -0.3:
                points.append((x, y, gfx.WHITE))
    elif kind == "clear":
        for i in range(8):
            angle = i * math.pi / 4 + t * 0.3
            for length in (10, 11, 12):
                points.append((math.floor(17 + math.cos(angle) * length + 0.5),
                               math.floor(20 + math.sin(angle) * length + 0.5),
                               gfx.SUN))
    return points


def _whole(value):
    return "--" if value is None else "%d" % round(value)


def draw(s, store, now):
    global _icon
    s.clear()
    _dots.forget()
    data = store.get("home")
    _icon = (group(data["code"]), _night(store, now))
    _picture(s, *_icon)

    high, low = _whole(data["hi"]), _whole(data["lo"])
    # The HI and LO labels move left to stay clear of long numbers.
    label_right = min(111, 123 - max(s.width(high), s.width(low)))
    # The degree sign goes, then the temperature moves left, when it is long.
    room = label_right - s.width("HI", 0) - 2
    temp = _whole(data["temp"]) + "°"
    if 38 + s.width(temp, 4) > room:
        temp = temp[:-1]
    s.text(temp, min(38, room - s.width(temp, 4)), 6, gfx.WHITE, 4)
    s.text(high, 126, 7, gfx.HOT, 1, 1)
    s.text("HI", label_right, 9, gfx.DIM, 0, 1)
    s.text(low, 126, 20, gfx.BLUE, 1, 1)
    s.text("LO", label_right, 22, gfx.DIM, 0, 1)

    s.rect(0, 40, gfx.WIDTH, 1, _RULE)
    s.text(_WEATHER.get(data["code"], (None, "--"))[1], 4, 45, gfx.ICE)
    direction = data["wind_dir"]
    compass = ("" if direction is None
               else _COMPASS[int((direction + 22.5) // 45) % 8])
    s.text("FEELS %s°   WIND %s %s"
           % (_whole(data["feels"]), _whole(data["wind_mph"]), compass),
           4, 56, gfx.DIM, 0)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    _dots.move(s, _motion(_icon[0], _icon[1], t))
