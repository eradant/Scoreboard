"""All four mountains: the last 24 hours as bars, the next five days beside."""

import config
import gfx
import snow

NAME = "mountains"
NEEDS = ("mountains",)
USES = ("recent_snow",)
STILL = True

_BAR_X = 56
_PER_INCH = 2.4  # columns, less when a bar would reach the five-day figure
_RULE = 0x242424


def draw(s, store, now):
    s.clear()
    s.text("LAST 24H", _BAR_X, 1, gfx.DIM, 0)
    s.text("5 DAY", 126, 1, gfx.DIM, 0, 1)
    rows = []
    for place, key in enumerate(config.MOUNTAIN_KEYS):
        recent = snow.recent_snow(store, key, now)
        total = snow.five_day_total(store, key, now)
        total = "+--" if total is None else "+%d" % int(total + 0.5)
        # Most snow first, unknown last; place keeps ties in config order.
        rows.append((recent is None, -(recent or 0), place, key, recent, total))
    rows.sort()

    scale = _PER_INCH
    for row in rows:
        recent, total = row[4:]
        if recent:
            room = (124 - s.width(total, 0) - s.width(snow.inches(recent))
                    - _BAR_X - 2)
            scale = min(scale, room / recent)

    for i, (_, _, _, key, recent, total) in enumerate(rows):
        y = 10 + i * 14
        leader = i == 0 and recent is not None and recent >= 0.5
        s.text(config.MOUNTAINS[key]["short"], 2, y,
               gfx.SUN if leader else gfx.WHITE)
        end = _BAR_X - 2  # where the figure goes when there is no bar
        if recent is not None:
            width = max(1, int(recent * scale + 0.5))
            s.rect(_BAR_X, y, width, 7, gfx.ICE if leader else gfx.BLUE)
            end = _BAR_X + width
        s.text(snow.inches(recent), end + 2, y, gfx.WHITE)
        s.text(total, 126, y + 1, gfx.ICE, 0, 1)
        if i < len(rows) - 1:
            s.rect(2, y + 10, 124, 1, _RULE)


def tick(s, store, now, t):
    pass
