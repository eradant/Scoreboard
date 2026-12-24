"""Snow at Diamond Lake, under Mt Thielsen: what fell, what is coming, and
whether the snow on the ground is building or settling."""

import config
import gfx
import pictures
import snow
import timeutil

NAME = "diamond_lake"
NEEDS = ("mountains",)
USES = ("recent_snow", "snotel")

_KEY = "diamond"
_SHORE = 43  # the row under the picture, where the five days start
_LINE = gfx.eye(0x51589E)
_TALLEST = 9  # rows, of the snow under a day

_dots = gfx.Dots()
_words = gfx.Words(edge=True)


def _trend(change):
    if change is None:
        return ""
    change = round(change)
    if not change:
        return "NO CHANGE"
    return "%s %d\"" % ("UP" if change > 0 else "DOWN", abs(change))


def draw(s, store, now):
    _dots.forget()
    _words.clear()
    pictures.show(s, "snow_" + _KEY)
    s.rect(0, _SHORE, gfx.WIDTH, 1, _LINE)
    s.rect(0, _SHORE + 1, gfx.WIDTH, gfx.HEIGHT, 0)
    _words.text(s, config.MOUNTAINS[_KEY]["name"], 3, 2, pictures.WHITE)
    for inches, x, label in (
            (snow.recent_snow(store, _KEY, now), 3, "24 HR"),
            (snow.three_days(store, _KEY, now), 36, "3 DAYS")):
        _words.text(s, snow.inches(inches), x, 12, pictures.icy, 2)
        _words.text(s, label, x + 1, 28, pictures.PALE, 0)
    depth, change = snow.ground(store, _KEY, now)
    if depth is not None:
        _words.text(s, snow.inches(depth) + " DEEP", 126, 3, pictures.SUN, 0, 1)
        _words.text(s, _trend(change), 126, 10, pictures.PALE, 0, 1)
    _words.text(s, "NEXT 5 DAYS", 3, 36, pictures.SUN, 0)

    forecast = snow.forecast(store, _KEY)
    noon = timeutil.noon(now)
    days = []
    for ahead in range(1, 6):
        day = timeutil.local(noon + ahead * timeutil.DAY)
        days.append((timeutil.WEEKDAYS[day[5]],
                     forecast.get(tuple(day[:3]), (None,))[0]))
    scale = min(1.1, _TALLEST / max(1, max(inches or 0 for _, inches in days)))
    for i, (weekday, inches) in enumerate(days):
        left = int(i * 25.6) + 1
        if inches is not None:
            for x in range(left, left + 23):
                edge = min(x - left, left + 22 - x, 3) / 3
                snow.bank(s, x, 63 - inches * scale * (0.6 + 0.4 * edge), each=1)
        middle = left + 11
        s.text(weekday, middle - 1, 46, pictures.PALE if i else pictures.WHITE,
               0, 1)
        s.text(snow.inches(inches), middle + 1, 46, pictures.ICE, 0)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    _dots.move(s, snow.falling(t, 16, _words, _SHORE))
