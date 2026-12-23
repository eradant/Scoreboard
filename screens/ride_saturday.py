"""The mountains in the order they are worth driving to on Saturday."""

import config
import gfx
import scoring
import snow

NAME = "ride_saturday"
NEEDS = ("mountains",)
USES = ("freezing",)
STILL = True

_BAND = 0x002400  # the dimmest green: anything brighter washes out the white
_OTHER = 0xB6B6B6


def _drive(hours):
    """1.75 -> "1H45"."""
    whole, minutes = divmod(int(hours * 60 + 0.5), 60)
    return "%dH%02d" % (whole, minutes) if minutes else "%dH" % whole


def draw(s, store, now):
    s.clear()
    s.text("RIDE SATURDAY", 3, 2, gfx.WHITE)
    for i, (key, inches, score) in enumerate(scoring.rank(store, now)):
        mountain = config.MOUNTAINS[key]
        y = 14 + i * 12 + (2 if i else 0)
        pick = i == 0 and score is not None
        if pick:
            s.rect(0, y - 2, gfx.WIDTH, 11, _BAND)
        s.text(mountain["short"], 4, y, gfx.WHITE if pick else _OTHER)
        s.text(snow.inches(inches), 82, y, gfx.WHITE if pick else gfx.ICE,
               1, 1)
        s.text(_drive(mountain["drive_h"]), 124, y,
               gfx.WHITE if pick else gfx.DIM, 1, 1)


def tick(s, store, now, t):
    pass
