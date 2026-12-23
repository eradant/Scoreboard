"""One road to the mountain at a time: surface, chain rule and temperature."""

import math

import config
import gfx
import timeutil

NAME = "road"
NEEDS = ("roads",)

RED = 0xFF2424
GROUND = 0x242449  # snow beside the road, dim so that it does not glare
_ASPHALT = 0x494949

_ROADS = (("shasta", "SISKIYOU SUMMIT"), ("ashland", "MT ASHLAND ROAD"))
# Oregon's road condition codes. Anything else is no report.
_SURFACES = {
    1: ("BARE PAVEMENT", gfx.GREEN), 2: ("SPOTS OF ICE", gfx.SUN),
    3: ("BLACK ICE", RED), 4: ("STANDING WATER", gfx.SUN),
    5: ("SNOW BREAKING UP", gfx.SUN), 6: ("PACKED SNOW", gfx.SUN),
}
# Oregon's chain restriction codes: a color, a headline and the details, none
# of which may ask less of a driver than the official rule does.
_TOWING = (RED, "CHAINS IF TOWING", "REQUIRED. ALSO OVER 10,000 LB")
_RULES = {
    "0": (gfx.GREEN, "NO CHAIN RULE"),
    "A": (gfx.HOT, "CARRY CHAINS", "OR TRACTION TIRES"),
    "B": _TOWING,
    "B1": _TOWING,
    "C": (RED, "CHAINS REQUIRED", "TRACTION TIRES OK UNDER 10,000",
          "LB IF NOT TOWING"),
    "D": (RED, "CHAINS REQUIRED", "TRACTION TIRES NOT ENOUGH"),
}
_UNKNOWN = (gfx.SUN, "CHECK TRIPCHECK")
_FLAKES = 22

_turn = None  # index in _ROADS
_words = gfx.Words()
_dots = gfx.Dots()
_dashes = []  # (x, y, width, phase) of the center line on each row
_snowing = False


def advance(store, now):
    global _turn
    _turn = 0 if _turn is None else (_turn + 1) % len(_ROADS)


def _current(report, now):
    """False once a report has run out, is too old whatever it says, or
    comes from the future."""
    until = report["until"]
    age = timeutil.age(report["at"], now)
    return (age is not None and age <= config.EXPIRE_SECONDS
            and (until is None or now <= until))


def _lines(report, now):
    """[(words, color, size)] for the rows below the title."""
    if report is None:
        return [("NO REPORT", gfx.DIM, 1), (_UNKNOWN[1], _UNKNOWN[0], 1)]
    if not _current(report, now):
        _, month, day, hour = timeutil.local(report["at"])[:4]
        when = "%s %d %d %s" % (timeutil.MONTHS[month - 1], day,
                                hour % 12 or 12, "AM" if hour < 12 else "PM")
        return [("OLD REPORT", gfx.SUN, 1), (when, gfx.DIM, 1)]
    words, rgb = _SURFACES.get(report["surface"], ("NO REPORT", gfx.DIM))
    rule = _RULES.get(report["chains"], _UNKNOWN)
    return ([(words, rgb, 1), (rule[1], rule[0], 1)]
            + [(detail, gfx.WHITE, 0) for detail in rule[2:]])


def _span(s, y, middle, half, rgb):
    """The pixels of row y that are less than half from middle."""
    left = math.floor(middle - half) + 1
    s.rect(left, y, math.ceil(middle + half) - left, 1, rgb)


def _picture(s, top):
    """The road running from the foot of the panel up to row top."""
    del _dashes[:]
    rows = gfx.HEIGHT - top
    for y in range(top, gfx.HEIGHT):
        k = (y - top) / rows  # 0 far off, 1 near
        middle = 64 + 14 * math.sin((1 - k) * 2.6) * (1 - k)
        half = 3 + k * 34
        s.rect(0, y, gfx.WIDTH, 1, GROUND)
        _span(s, y, middle, half + 1.5, gfx.WHITE)
        _span(s, y, middle, half, _ASPHALT)
        _dashes.append((int(middle - k * 1.5 + 0.5), y, 1 + int(k * 3 + 0.5),
                        1 / (k + 0.18) * 5))


def draw(s, store, now):
    global _snowing
    s.clear()
    _dots.forget()
    _words.clear()
    key, title = _ROADS[_turn or 0]
    report = store.get("roads").get(key)
    current = report is not None and _current(report, now)
    _snowing = current and report["snowing"]
    _words.text(s, title, 3, 2, gfx.WHITE)
    if current:
        temp = report["temp_f"]
        _words.text(s, "--°" if temp is None else "%d°" % round(temp),
                    126, 2, gfx.ICE, 1, 1)
    y = 13
    for words, rgb, size in _lines(report, now):
        _words.text(s, words, 3, y, rgb, size)
        y += 10 if size else 6
    _picture(s, y + 1)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    _dots.move(s, [])  # lift the snow before painting under it
    for x, y, width, phase in _dashes:
        s.rect(x, y, width, 1,
               gfx.SUN if (phase + t * 3) % 2 < 1 else _ASPHALT)
    if _snowing:
        _dots.move(s, [
            point for point in gfx.flakes(t, _FLAKES, gfx.WHITE, speed=16)
            if not _words.covers(point[0], point[1])])
