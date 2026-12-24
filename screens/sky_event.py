"""Days to the next meteor shower or eclipse, over Mt Thielsen. Needs only the
clock."""

import math

import gfx
import pictures
import tables
import timeutil

NAME = "sky_event"
NEEDS = ()

_NIGHT_ENDS = 6 * 3600  # a shower's night lasts until this long after midnight
_TRAIL = [gfx.eye(gfx.mix(0xFFFFFF, 0x24346D, k / 12)) for k in range(13)]

_dots = gfx.Dots()
_meteors = False  # only showers have them
_words = gfx.Words(edge=True)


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
    _dots.forget()
    _words.clear()
    _meteors = False
    found = next_event(now)
    if found is None:  # the rotation does not show it then
        s.clear()
        return
    pictures.show(s, "sky_event")
    days, _, month, day, name = found
    shower = _is_shower(name)
    _meteors = shower
    _words.text(s, name, min(3, gfx.WIDTH - s.width(name)), 3, pictures.WHITE)
    if days:
        width = _words.text(s, str(days), 3, 13, pictures.icy, 4)
        _words.text(s, "DAY" if days == 1 else "DAYS", 3 + width + 4, 34,
                    pictures.PALE)
    else:
        _words.text(s, "TONIGHT" if shower else "TODAY", 3, 22, pictures.icy, 2)
    _words.text(s, "%s %s %d" % ("PEAK" if shower else "ON",
                            timeutil.MONTHS[month - 1], day), 3, 45, pictures.SUN)
    if shower:
        # The moon at about midnight of the peak night.
        night = timeutil.noon(now - _NIGHT_ENDS) + days * timeutil.DAY
        lit = timeutil.moon(night + timeutil.DAY // 2)[0]
        word, color = (("DARK MOON", pictures.GREEN) if lit <= 30
                       else ("HALF MOON", pictures.SUN) if lit <= 70
                       else ("BRIGHT MOON", pictures.PALE))
        _words.text(s, word, 3, 56, color, 0)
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
                if (0 <= px < gfx.WIDTH and 0 <= py < gfx.HEIGHT
                        and not _words.covers(px, py)):
                    points.append((px, py, _TRAIL[j]))
    _dots.move(s, points)
