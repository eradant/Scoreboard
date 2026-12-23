"""Water in the snow compared with normal for the date."""

import gfx
import snow

NAME = "snowpack"
NEEDS = ("snotel",)
STILL = True

# Shasta's station gives a depth only, so it has no normal to compare with.
_STATIONS = (("ashland", "ASHLAND"), ("bachelor", "BACHELOR"),
             ("meadows", "MT HOOD"))
_TRACK = 0x24246D
_NORMAL_X = 103  # where a bar of 100% ends


def _percent(reading, now):
    """Percent of the median, or None if that cannot be said."""
    if (reading is None or reading["swe"] is None or not reading["median"]
            or not snow.current(reading["swe_date"], now)):
        return None
    return int(reading["swe"] * 100 / reading["median"] + 0.5)


def draw(s, store, now):
    s.clear()
    s.text("SNOWPACK", 3, 2, gfx.WHITE)
    s.text("VS NORMAL", 126, 3, gfx.DIM, 0, 1)
    for y in range(20, 63, 2):
        s.px(_NORMAL_X, y, gfx.WHITE)
    data = store.get("snotel")
    for i, (key, name) in enumerate(_STATIONS):
        y = 14 + i * 17
        percent = _percent(data.get(key), now)
        s.text(name, 3, y, gfx.DIM, 0)
        figure = "--" if percent is None else "%d%%" % percent
        s.rect(3, y + 7, 100, 6, _TRACK)
        if percent is not None:
            color = (gfx.HOT if percent < 50
                     else gfx.SUN if percent < 70 else gfx.ICE)
            # A full bar stops a column short of a very wide figure.
            full = min(100, 122 - s.width(figure))
            s.rect(3, y + 7, min(percent, full), 6, color)
        s.text(figure, 126, y + 6, gfx.WHITE, 1, 1)


def tick(s, store, now, t):
    pass
