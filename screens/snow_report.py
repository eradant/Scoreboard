"""One mountain at a time: new snow, what is coming and depth, on its portrait."""

import config
import gfx
import pictures
import snow

NAME = "snow_report"
NEEDS = ("mountains",)
USES = ("recent_snow", "snotel", "shasta")

_turns = snow.Turns()
_dots = gfx.Dots()
_words = gfx.Words(edge=True)


def advance(store, now):
    _turns.advance(store)


def draw(s, store, now):
    _dots.forget()
    _words.clear()
    key = _turns.shown(store)
    pictures.show(s, "snow_" + key)
    _words.text(s, config.MOUNTAINS[key]["name"], 3, 3, pictures.WHITE)
    _words.text(s, snow.inches(snow.recent_snow(store, key, now)), 3, 14,
                pictures.icy, 4)
    _words.text(s, "LAST 24H", 3, 46, pictures.WHITE, 0)
    total = snow.five_day_total(store, key, now)
    _words.text(s, "+%s 5 DAYS" % snow.inches(total), 3, 55, pictures.ICE, 0)
    depth, _ = snow.ground(store, key, now)
    if depth is not None:
        _words.text(s, snow.inches(depth) + " DEEP", 126, 3, pictures.SUN, 0, 1)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    _dots.move(s, snow.falling(t, 26, _words))
