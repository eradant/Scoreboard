"""Days to the next meteor shower or eclipse. Needs only the clock."""

import math

import gfx
import tables
import timeutil

NAME = "sky_event"
NEEDS = ()

_NIGHT_ENDS = 6 * 3600  # a shower's night lasts until this long after midnight
_TRAIL = 0x24246D

_dots = gfx.Dots()
_meteors = False  # only showers have them
_words = gfx.Words()


def _is_shower(name):
    return "ECLIPSE" not in name


def next_event(now):
    """(days, year, month, day, name) of the next event, or None."""
    for year, month, day, name in tables.SKY_EVENTS:
        at = now - _NIGHT_ENDS if _is_shower(name) else now
        days = timeutil.days_to(at, year, month, day)
        if days >= 0:
            return days, year, month, day, name
    return None


def ready(store, now):
    return next_event(now) is not None


def draw(s, store, now):
    global _meteors
    s.clear()
    _dots.forget()
    _words.clear()
    _meteors = False
    found = next_event(now)
    if found is None:  # the rotation does not show it then
        return
    days, _, month, day, name = found
    shower = _is_shower(name)
    _meteors = shower
    _words.text(s, name, min(3, gfx.WIDTH - s.width(name)), 3, gfx.WHITE)
    if days:
        width = _words.text(s, str(days), 3, 15, gfx.ICE, 4)
        _words.text(s, "DAY" if days == 1 else "DAYS", 3 + width + 7, 35,
                    gfx.ICE)
    else:
        _words.text(s, "TONIGHT" if shower else "TODAY", 3, 22, gfx.ICE, 2)
    _words.text(s, "%s %s %d" % ("PEAK" if shower else "ON",
                            timeutil.MONTHS[month - 1], day), 3, 49, gfx.SUN)
    if shower:
        # The moon at about midnight of the peak night.
        night = timeutil.noon(now - _NIGHT_ENDS) + days * timeutil.DAY
        lit = timeutil.moon(night + timeutil.DAY // 2)[0]
        word, color = (("DARK MOON", gfx.GREEN) if lit <= 30
                       else ("HALF MOON", gfx.SUN) if lit <= 70
                       else ("BRIGHT MOON", gfx.DIM))
        _words.text(s, word, 126, 51, color, 0, 1)
    gfx.stars(s, 40, _words)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    """Shooting stars, passing behind the words."""
    points = []
    if _meteors:
        for i in range(4):
            turn = t * 0.45 + i * 0.27
            k = turn % 1
            if k >= 0.45:
                continue
            x = 70 + gfx.noise(i + math.floor(turn) * 7) * 58
            y = -4 + i * 5
            for j in range(13):
                px = math.floor(x - k * 110 + j + 0.5)
                py = math.floor(y + k * 62 - j * 0.56 + 0.5)
                if not _words.covers(px, py):
                    points.append((px, py,
                                   gfx.mix(gfx.WHITE, _TRAIL, j / 13)))
    _dots.move(s, points, behind=True)
