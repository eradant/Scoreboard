"""All four mountains as snow stakes: white for the last 24 hours, and blue on
top for what the next five days should add, to one scale."""

import math

import config
import gfx
import pictures
import snow

NAME = "mountains"
NEEDS = ("mountains",)
USES = ("recent_snow",)
STILL = True

_GROUND = 62  # the row where no snow is
_TALLEST = 29  # rows, up to the figure for what is coming
_PER_INCH = 1.28  # rows, or fewer when that would be too tall
_COMING = [gfx.eye(gfx.mix(0x3F78D4, 0x1A3E84, k / 7)) for k in range(8)]
_STAKE = [gfx.eye(rgb) for rgb in (0xD23C32, 0x8F241D, 0xF2F2F2, 0xA9B2C8)]

_dots = gfx.Dots()
_words = gfx.Words(edge=True)


def draw(s, store, now):
    _dots.forget()
    _words.clear()
    pictures.show(s, "stakes")
    rows = [(key, snow.recent_snow(store, key, now),
             snow.five_day_total(store, key, now))
            for key in config.MOUNTAIN_KEYS]
    deepest = max((recent or 0) + (coming or 0) for _, recent, coming in rows)
    scale = min(_PER_INCH, _TALLEST / max(1, deepest))
    most = max(recent or 0 for _, recent, _ in rows)
    for i, (key, recent, coming) in enumerate(rows):
        left = i * 32
        white = (recent or 0) * scale
        blue = white + (coming or 0) * scale
        for x in range(left + 1, left + 31):
            # Rounded shoulders, and a top that is not quite level.
            round_ = math.sin((x - left) / 32 * math.pi) ** 0.35
            uneven = snow.lumps(x) * min(1, blue / 4)
            if blue:
                snow.bank(s, x, _GROUND - blue * round_ + uneven, _COMING, 4)
            if white:
                snow.bank(s, x, _GROUND - white * round_ + uneven)
        for y in range(27, gfx.HEIGHT):
            band = 0 if y % 6 < 3 else 2
            s.px(left + 15, y, _STAKE[band])
            s.px(left + 16, y, _STAKE[band + 1])
        if i:
            s.rect(left, 0, 1, gfx.HEIGHT, 0)
        leader = recent is not None and recent >= 0.5 and recent == most
        _words.text(s, config.MOUNTAINS[key]["short"], left + 16, 2,
                    pictures.SUN if leader else pictures.PALE, 0, 0.5)
        _words.text(s, snow.inches(recent), left + 17, 10, pictures.WHITE, 2,
                    0.5)
        _words.text(s, "+--" if coming is None else "+%d" % int(coming + 0.5),
                    left + 31, 27, pictures.ICE, 0, 1)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    _dots.move(s, snow.falling(t, 16, _words))
