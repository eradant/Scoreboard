"""Rain or snow line: snow falls on the range above the pink line, which is the
highest the freezing level gets in the next 48 hours, and rain below it."""

import config
import gfx
import pictures

NAME = "freezing_level"
NEEDS = ("freezing",)
STILL = True

_AHEAD = 48 * 3600
# In config order: a label, its column, and the row of the painted summit.
_PLACES = (("ASHL", 16, 31), ("SHAS", 49, 15), ("BACH", 82, 21),
           ("DIAM", 113, 17))
_BASE = 46  # the row of every mountain's base
_HIGHEST, _LOWEST = 10, 48  # the line stays between the title and the names
_FAINT_PINK = gfx.eye(0x6A3450)
_RAIN = gfx.eye(0x8FC0F0)

_dots = gfx.Dots()
_words = gfx.Words(edge=True)
_line = []  # the row of the line in each column, None where it is not known


def _warmest(levels, now):
    """The highest freezing level of the next 48 hours, or None."""
    ahead = [feet for epoch, feet in levels if now <= epoch <= now + _AHEAD]
    return max(ahead) if ahead else None


def _row(feet, mountain, summit):
    """The row for a height, between the mountain's own base and top."""
    base, top = mountain["base_ft"], mountain["top_ft"]
    row = _BASE - (feet - base) / (top - base) * (_BASE - summit)
    if feet > base:  # rain at the base has to show
        row = min(row, _BASE - 1)
    return max(_HIGHEST, min(_LOWEST, row))


def draw(s, store, now):
    _dots.forget()
    _words.clear()
    del _line[:]
    data = store.get("freezing")
    levels = [_warmest(data.get(key, ()), now) for key in config.MOUNTAIN_KEYS]
    points = [(x, _row(feet, config.MOUNTAINS[key], summit))
              for key, feet, (_, x, summit)
              in zip(config.MOUNTAIN_KEYS, levels, _PLACES) if feet is not None]
    for x in range(gfx.WIDTH):
        known = levels[min(x // 32, 3)] is not None
        _line.append(int(gfx.curve(points, x) + 0.5) if known else None)

    # Two pictures of the range: in snow, and as it looks in the rain.
    colors, slots = pictures.read("range")
    size = gfx.WIDTH * gfx.HEIGHT
    whole = bytearray(slots[:size])
    for x, row in enumerate(_line):
        if row is not None:
            for at in range(row * gfx.WIDTH + x, size, gfx.WIDTH):
                whole[at] = slots[size + at]
    s.picture(colors, whole)
    for x, row in enumerate(_line):
        if row is not None:
            s.px(x, row - 1, _FAINT_PINK)
            s.px(x, row, pictures.PINK)
            s.px(x, row + 1, _FAINT_PINK)

    _words.text(s, "FREEZING LEVEL", 3, 2, pictures.WHITE, 0)
    _words.text(s, "NEXT 48H", 126, 2, pictures.PALE, 0, 1)
    for key, feet, (label, x, _) in zip(config.MOUNTAIN_KEYS, levels, _PLACES):
        rain = feet is not None and feet > config.MOUNTAINS[key]["base_ft"]
        _words.text(s, label, x, 51, pictures.HOT if rain else pictures.WHITE,
                    0, 0.5)
        _words.text(s, "--" if feet is None else "%.1fK" % (feet / 1000), x,
                    58, pictures.PINK, 0, 0.5)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    points = []
    for x, y, _ in gfx.flakes(t, 26, 0, 50, 6):
        row = _line[x]
        if row is not None and 8 < y < row - 1:
            points.append((x, y, pictures.WHITE))
    for x, y, _ in gfx.flakes(t, 26, 0, 50, 30):
        row = _line[x]
        if row is not None and row + 1 < y < 49:
            points += ((x, y, _RAIN), (x, y + 1, _RAIN))
    _dots.move(s, [point for point in points
                   if not _words.covers(point[0], point[1])])
