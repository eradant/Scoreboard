"""One road to the mountain at a time: surface, chain rule and temperature,
over the view through the windshield."""

import math

import config
import gfx
import pictures
import timeutil

NAME = "road"
NEEDS = ("roads",)

_FAR = 38  # the row where the road comes into view
_POSTS = 5  # reflector posts on each side
_POST = gfx.eye(0x9AA3B4)
_SNOW = [gfx.eye(rgb) for rgb in (0x5A6480, 0x98A2BC, 0xFFFFFF)]

_ROADS = (("shasta", "SISKIYOU SUMMIT"), ("ashland", "MT ASHLAND ROAD"))
# Oregon's road condition codes. Anything else is no report.
_SURFACES = {
    1: ("BARE PAVEMENT", pictures.GREEN), 2: ("SPOTS OF ICE", pictures.SUN),
    3: ("BLACK ICE", pictures.RED), 4: ("STANDING WATER", pictures.SUN),
    5: ("SNOW BREAKING UP", pictures.SUN), 6: ("PACKED SNOW", pictures.SUN),
}
# Oregon's chain restriction codes: a color, a headline and the details, none
# of which may ask less of a driver than the official rule does.
_TOWING = (pictures.RED, "CHAINS IF TOWING", "REQUIRED. ALSO OVER 10,000 LB")
_RULES = {
    "0": (pictures.GREEN, "NO CHAIN RULE"),
    "A": (pictures.HOT, "CARRY CHAINS", "OR TRACTION TIRES"),
    "B": _TOWING,
    "B1": _TOWING,
    "C": (pictures.RED, "CHAINS REQUIRED", "TRACTION TIRES OK UNDER 10,000",
          "LB IF NOT TOWING"),
    "D": (pictures.RED, "CHAINS REQUIRED", "TRACTION TIRES NOT ENOUGH"),
}
_UNKNOWN = (pictures.SUN, "CHECK TRIPCHECK")
_FLAKES = 22

_turn = None  # index in _ROADS
_words = gfx.Words(edge=True)
_dots = gfx.Dots()
_snowing = False
_horizon = _FAR  # nothing moves above this row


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
        return [("NO REPORT", pictures.PALE, 1), (_UNKNOWN[1], _UNKNOWN[0], 1)]
    if not _current(report, now):
        _, month, day, hour = timeutil.local(report["at"])[:4]
        when = "%s %d %d %s" % (timeutil.MONTHS[month - 1], day,
                                hour % 12 or 12, "AM" if hour < 12 else "PM")
        return [("OLD REPORT", pictures.SUN, 1), (when, pictures.PALE, 1)]
    words, rgb = _SURFACES.get(report["surface"], ("NO REPORT", pictures.PALE))
    rule = _RULES.get(report["chains"], _UNKNOWN)
    return ([(words, rgb, 1), (rule[1], rule[0], 1)]
            + [(detail, pictures.WHITE, 0) for detail in rule[2:]])


def draw(s, store, now):
    global _snowing, _horizon
    _dots.forget()
    _words.clear()
    pictures.show(s, "road")
    key, title = _ROADS[_turn or 0]
    report = store.get("roads").get(key)
    current = report is not None and _current(report, now)
    _snowing = current and report["snowing"]
    _words.text(s, title, 3, 2, pictures.WHITE)
    if current:
        temp = report["temp_f"]
        _words.text(s, "--°" if temp is None else "%d°" % round(temp),
                    126, 2, pictures.ICE, 1, 1)
    lines = _lines(report, now)
    end = 13 + sum(10 if size else 6 for _, _, size in lines)
    _horizon = max(_FAR, end)
    if end > _FAR - 4:  # a long rule needs some of the road
        s.rect(0, 31, gfx.WIDTH, end - 31, 0)
    y = 13
    for words, rgb, size in lines:
        _words.text(s, words, 3, y, rgb, size)
        y += 10 if size else 6
    tick(s, store, now, 0)


def _middle(k):
    """The column of the middle of the road, k from 0 far off to 1 near."""
    return 70 + (1 - k) * (1 - k) * 14


def tick(s, store, now, t):
    points = []
    for i in range(_POSTS):
        k = (i / _POSTS + t * 0.11) % 1
        k *= k
        y = _FAR + k * 28
        middle, half = _middle(k), 3 + k * 46
        for x in (middle - half * 1.1, middle + half * 1.1):
            height = 1 + k * 9
            for j in range(math.ceil(height)):
                points.append((x, y - j, pictures.HOT if j > height - 2 - k * 2
                               else _POST))
        for j in range(1 + int(k * 4)):  # the center line
            points.append((middle + k + j / 8, y + j, pictures.SUN))
    if _snowing:
        for i in range(_FLAKES):  # out of the dark toward the windshield
            k = (gfx.noise(i) + t * 0.45) % 1
            angle, reach = gfx.noise(i + 60) * 6.28, k * k * 70
            points.append((82 + math.cos(angle) * reach * 1.3,
                           38 + math.sin(angle) * reach, _SNOW[int(k * 3)]))
    _dots.move(s, [
        (int(x), int(y), rgb) for x, y, rgb in points
        if 0 <= x < gfx.WIDTH and _horizon <= y < gfx.HEIGHT
        and not _words.covers(int(x), int(y))])
