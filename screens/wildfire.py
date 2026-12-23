"""Fires burning around home: a radar of them, and the two nearest."""

import math

import config
import gfx
import rivers

NAME = "wildfire"
NEEDS = ("fires",)

_RING = 0x244949
_SWEEP = (0x006D49, 0x004924, 0x002424)  # the leading edge first
_DEGREES = {"N": 0, "NE": 45, "E": 90, "SE": 135, "S": 180, "SW": 225,
            "W": 270, "NW": 315}
_COLUMN = 68  # where the words about the fires start
_WIDEST = gfx.WIDTH - 1 - _COLUMN

_dots = gfx.Dots()
_radar = (31, 32, 30)  # x, y and radius on the panel


def _radar_picture(s, fires):
    """Three rings, the outermost at the search radius, and the fires."""
    x, y, radius = _radar
    for ring in (radius // 3, radius * 2 // 3, radius):
        for step in range(ring * 6):
            angle = step / ring
            s.px(math.floor(x + ring * math.cos(angle) + 0.5),
                 math.floor(y + ring * math.sin(angle) + 0.5), _RING)
    s.disc(x, y, 1, gfx.WHITE)
    for place in range(len(fires) - 1, -1, -1):  # the nearest goes on top
        fire = fires[place]
        out = min(fire["miles"] / config.FIRE_RADIUS_MILES, 1) * radius
        angle = math.radians(_DEGREES[fire["bearing"]])
        fx = math.floor(x + out * math.sin(angle) + 0.5)
        fy = math.floor(y - out * math.cos(angle) + 0.5)
        s.disc(fx, fy, 2 if place < 2 else 1, gfx.HOT)
        if place == 0:
            s.disc(fx, fy, 1, gfx.SUN)


def _name(s, fire):
    """As much of the fire's name as fits in the column."""
    name = fire["name"].upper()
    while s.width(name, 0) > _WIDEST:
        name = name[:-1]
    return name.rstrip()


def _where(fire):
    return "%d MI %s" % (fire["miles"], fire["bearing"])


def _size(fire):
    acres = fire["acres"]
    if acres is None:
        return "SIZE --"
    return "%s ACRES" % rivers.commas(int(acres + 0.5))


def draw(s, store, now):
    global _radar
    s.clear()
    _dots.forget()
    fires = store.get("fires")
    _radar = (31, 32, 30) if fires else (64, 26, 24)
    _radar_picture(s, fires)
    if not fires:
        s.text("NO FIRES NEARBY", 64, 55, gfx.WHITE, 1, 0.5)
    else:
        count = len(fires)
        s.text("%d FIRE%s" % (count, "" if count == 1 else "S"), _COLUMN, 2,
               gfx.WHITE)
        first = fires[0]
        s.text(_where(first), _COLUMN, 12, gfx.HOT)
        s.text(_name(s, first), _COLUMN, 21, gfx.WHITE, 0)
        s.text(_size(first), _COLUMN, 28, gfx.DIM, 0)
        held = first["held"]
        s.text("HELD --" if held is None else "%d%% HELD" % held,
               _COLUMN, 35, 0x49DB6D, 0)
        if count > 1:
            s.text(_where(fires[1]), _COLUMN, 43, gfx.HOT)
            s.text(_name(s, fires[1]), _COLUMN, 51, gfx.WHITE, 0)
            s.text(_size(fires[1]), _COLUMN, 58, gfx.DIM, 0)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    """The radar's sweep, behind everything else."""
    x, y, radius = _radar
    points = []
    for trail, rgb in enumerate(_SWEEP):
        angle = t * 1.2 - trail * 0.06
        dx, dy = math.cos(angle), math.sin(angle)
        for out in range(2, radius):
            points.append((math.floor(x + out * dx + 0.5),
                           math.floor(y + out * dy + 0.5), rgb))
    _dots.move(s, points, behind=True)
