"""Rain or snow line: each mountain against the freezing level."""

import math

import config
import gfx

NAME = "freezing_level"
NEEDS = ("freezing",)
STILL = True

_AHEAD = 48 * 3600
_LABELS = ("ASHL", "SHAS", "BACH", "HOOD")  # in config order
_LINE = 0xFF4992
_UNKNOWN = 0x494949


def _row(feet):
    return math.floor(56.5 - (feet - 2500) / 6800 * 46)


def _warmest(levels, now):
    """The highest freezing level of the next 48 hours, or None."""
    ahead = [feet for epoch, feet in levels if now <= epoch <= now + _AHEAD]
    return max(ahead) if ahead else None


def _mountain(s, x, base, top, feet):
    """A triangle from base to top, orange where it would rain."""
    bottom, summit = _row(base), _row(top)
    if feet is None:
        rain_below = None
    elif feet >= top:
        rain_below = summit - 1  # rain to the top
    elif feet <= base:
        rain_below = bottom  # snow to the base
    else:  # mixed: at least a row of each
        rain_below = min(max(_row(feet), summit), bottom - 1)
    for y in range(summit, bottom + 1):
        half = 2 + int((y - summit) / (bottom - summit) * 8 + 0.5)
        if rain_below is None:
            rgb = _UNKNOWN
        else:
            rgb = gfx.HOT if y > rain_below else gfx.WHITE
        s.rect(x + 13 - half, y, half * 2 + 1, 1, rgb)


def draw(s, store, now):
    s.clear()
    s.text("FREEZING LEVEL", 3, 1, gfx.WHITE, 0)
    s.text("NEXT 48H", 126, 1, gfx.DIM, 0, 1)
    levels = store.get("freezing")
    for i, key in enumerate(config.MOUNTAIN_KEYS):
        mountain = config.MOUNTAINS[key]
        base = mountain["base_ft"]
        feet = _warmest(levels.get(key, ()), now)
        x = 3 + i * 32
        _mountain(s, x, base, mountain["top_ft"], feet)
        # Under the line, or under the mountain if the line crosses it.
        label_y = _row(base) + 3
        if feet is not None:
            line = max(9, min(50, _row(feet)))  # kept between title and names
            for k in range(0, 27, 2):
                s.px(x + k, line, _LINE)
            if line + 3 > _row(base) + 1:
                label_y = line + 3
        s.text("--" if feet is None else "%.1fK" % (feet / 1000), x + 13,
               label_y, _LINE, 0, 0.5)
        rain = feet is not None and feet > base
        s.text(_LABELS[i], x + 13, 59, gfx.HOT if rain else gfx.DIM, 0, 0.5)


def tick(s, store, now, t):
    pass
