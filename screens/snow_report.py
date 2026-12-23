"""One mountain at a time: new snow, what is coming and depth, on its skyline."""

import math

import config
import gfx
import snow

NAME = "snow_report"
NEEDS = ("mountains",)
USES = ("recent_snow", "snotel", "shasta")

_SHADE = 0x24496D
_ROCK = 0x496DB6
_SKY_SNOW = 0x6D92DB
_LEFT = 44  # where the skyline starts
_SNOW_LINE = 44  # no white cap on ground lower than this row
_SKYLINES = {
    "ashland": ((44, 66), (62, 50), (76, 41), (88, 32), (95, 30), (104, 31),
                (114, 40), (130, 47)),
    "shasta": ((44, 66), (62, 49), (74, 33), (79, 31), (84, 37), (101, 17),
               (107, 20), (118, 37), (130, 52)),
    "bachelor": ((44, 66), (62, 52), (78, 36), (89, 25), (95, 22), (101, 25),
                 (113, 37), (130, 52)),
    "meadows": ((44, 66), (60, 54), (76, 40), (88, 26), (97, 14), (102, 21),
                (107, 26), (117, 42), (130, 52)),
}

_turns = snow.Turns()
_dots = gfx.Dots()
_name_right = 0  # snow does not fall across the name


def advance(store, now):
    _turns.advance(store)


def _mountain(s, key):
    points = _SKYLINES[key]
    for x in range(_LEFT, gfx.WIDTH):
        ridge = gfx.curve(points, x)
        top = math.ceil(ridge)
        shade = _SHADE if gfx.curve(points, x + 1) > ridge else _ROCK
        s.rect(x, top, 1, gfx.HEIGHT - top, shade)
        if ridge < _SNOW_LINE:
            cap = math.ceil(ridge + 7 + 4 * math.sin(x * 1.3))
            s.rect(x, top, 1, cap - top, gfx.WHITE)
    if key == "ashland":  # the radar dome on its summit
        s.rect(97, 27, 1, 4, gfx.DIM)
        s.disc(97, 26, 2, gfx.WHITE)


def _depth(store, key, now):
    """Inches on the ground from the nearest station, or None."""
    source = "snotel" if config.MOUNTAINS[key]["snotel"] else "shasta"
    if store.expired(source, now):
        return None
    reading = store.get(source)
    if source == "snotel":
        reading = reading.get(key)
    if reading is None or not snow.current(reading["date"], now):
        return None
    return reading["depth"]


def draw(s, store, now):
    global _name_right
    s.clear()
    _dots.forget()
    key = _turns.shown(store)
    name = config.MOUNTAINS[key]["name"]
    _mountain(s, key)
    _name_right = s.width(name) + 6
    s.rect(0, 0, _name_right, 12, 0)
    s.text(name, 3, 3, gfx.WHITE)
    s.text(snow.inches(snow.recent_snow(store, key, now)), 3, 14, gfx.ICE, 4)
    s.text("LAST 24H", 3, 46, gfx.WHITE, 0)
    total = snow.five_day_total(store, key, now)
    s.text("+%s 5 DAYS" % snow.inches(total), 3, 55, gfx.ICE, 0)
    depth = _depth(store, key, now)
    if depth is not None:
        s.text(snow.inches(depth) + " DEEP", 126, 3, gfx.SUN, 0, 1)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    _dots.move(s, [point for point in gfx.flakes(t, 30, _SKY_SNOW)
                   if point[0] >= _name_right or point[1] >= 12], behind=True)
