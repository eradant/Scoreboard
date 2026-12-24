"""The mountain most worth driving to on Saturday, and the others under it."""

import config
import gfx
import pictures
import scoring
import snow

NAME = "ride_saturday"
NEEDS = ("mountains",)
USES = ("freezing",)
STILL = True

_FOOT = 43  # the row under the picture
_LINE = gfx.eye(0x6A4A7C)

_dots = gfx.Dots()
_words = gfx.Words(edge=True)
_picked = False


def _drive(hours):
    """1.75 -> "1 HR 45"."""
    whole, minutes = divmod(int(hours * 60 + 0.5), 60)
    return "%d HR %02d" % (whole, minutes) if minutes else "%d HR" % whole


def draw(s, store, now):
    global _picked
    _dots.forget()
    _words.clear()
    ranked = scoring.rank(store, now)
    key, inches, score = ranked[0]
    _picked = score is not None
    if _picked:
        mountain = config.MOUNTAINS[key]
        pictures.show(s, "snow_" + key)
        s.rect(0, _FOOT, gfx.WIDTH, 1, _LINE)
        s.rect(0, _FOOT + 1, gfx.WIDTH, gfx.HEIGHT, 0)
        _words.text(s, mountain["name"], 3, 10, pictures.WHITE)
        figure = snow.inches(inches)
        end = 3 + _words.text(s, figure, 3, 21, pictures.icy, 2)
        _words.text(s, "NEW", end + 3, 30, pictures.ICE, 0)
        _words.text(s, _drive(mountain["drive_h"]), 126, 35, pictures.GREEN, 0,
                    1)
        ranked = ranked[1:]
        y, gap = 46, 9
    else:
        s.clear()
        y, gap = 16, 16
    _words.text(s, "RIDE SATURDAY", 3, 2, pictures.SUN, 0)
    for key, inches, _ in ranked:
        mountain = config.MOUNTAINS[key]
        _words.text(s, mountain["short"], 3, y, pictures.PALE, 0)
        _words.text(s, snow.inches(inches), 74, y, pictures.ICE, 0, 1)
        _words.text(s, _drive(mountain["drive_h"]), 126, y, pictures.PALE, 0, 1)
        y += gap
    tick(s, store, now, 0)


def tick(s, store, now, t):
    _dots.move(s, snow.falling(t, 14, _words, _FOOT) if _picked else [])
