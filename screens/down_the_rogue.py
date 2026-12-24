"""Flow at three gauges down the Rogue, on a map from the Cascades on the right
to the Pacific on the left."""

import config
import gfx
import pictures
import rivers

NAME = "down_the_rogue"
NEEDS = ("river",)
STILL = True

# Name, gauge, its place on the map, and the label: a column, its row and the
# part of its width left of that column.
_ALONG = (("DODGE", "14339000", (113, 30), 126, 11, 1),
          ("GRANTS PASS", config.GRANTS_PASS, (81, 39), 65, 45, 0),
          ("AGNESS", "14372300", (33, 26), 20, 33, 0))
_GLINTS = 9
_FAINT = gfx.eye(0xBFE6FF)

_dots = gfx.Dots()
_words = gfx.Words(edge=True)
_course = b""  # (column, row) pairs from the mountains to the sea


def draw(s, store, now):
    global _course
    _dots.forget()
    _words.clear()
    colors, slots = pictures.read("map")
    size = gfx.WIDTH * gfx.HEIGHT
    _course = slots[size:]
    s.picture(colors, slots[:size])
    for name, gauge, (at_x, at_y), x, y, align in _ALONG:
        s.disc(at_x, at_y, 1, pictures.SUN)
        cfs = rivers.reading(store, gauge, now)["cfs"]
        _words.text(s, rivers.commas(cfs), x, y, pictures.WHITE, 1, align)
        _words.text(s, name, x, y + 9, pictures.SUN, 0, align)
    _words.text(s, "CFS", 126, 57, pictures.PALE, 0, 1)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    """Glints running down to the sea."""
    count = len(_course) // 2
    points = []
    for i in range(_GLINTS):
        at = int((i / _GLINTS + t * 0.045) % 1 * count) * 2
        x, y = _course[at], _course[at + 1]
        points += ((x, y, pictures.WHITE), (x, y + 1, _FAINT))
    _dots.move(s, [point for point in points if point[1] < gfx.HEIGHT
                   and not _words.covers(point[0], point[1])])
