"""The layout the three alert screens share: striped bars that run along the
top and bottom, a title, a line under it, one big value and sometimes a line
saying when, all on black."""

import gfx

_ROWS = (0, 1, 2, 61, 62, 63)
_PERIOD = 12  # columns from one stripe to the next
_LIT = 6
_SPEED = 14  # columns a second
_DOT = 124  # the stripes stop short here, in the rows of the amber dot

_color = 0  # of the bars on the panel
_offset = 0  # how far they have moved, less than _PERIOD


def _lean(y):
    """The stripes slant, mirrored between the top and bottom bars."""
    return y if y < 32 else 63 - y


def _end(y):
    return _DOT if y >= 62 else gfx.WIDTH


def draw(s, color, title, subject, value, unit="", when=""):
    global _color, _offset
    _color, _offset = color, 0
    s.clear()
    for y in _ROWS:
        for left in range(-_lean(y) % _PERIOD - _PERIOD, _end(y), _PERIOD):
            s.rect(left, y, min(_LIT, _end(y) - left), 1, color)
    # With a line saying when, the others close up to make room for it.
    title_y, subject_y, value_y = (7, 25, 36) if when else (8, 28, 42)
    s.text(title, 64, title_y, gfx.WHITE, 2, 0.5)
    s.text(subject, 64, subject_y, gfx.ICE, 1, 0.5)
    after = 3 + s.width(unit) if unit else 0
    left = 64 - (s.width(value, 2) + after) // 2
    width = s.text(value, left, value_y, color, 2)
    if unit:
        s.text(unit, left + width + 3, value_y + 7, gfx.WHITE)
    if when:
        s.text(when, 64, 52, gfx.SUN, 1, 0.5)


def tick(s, store, now, t):
    """Slide the bars left, changing only the two pixels a stripe that differ."""
    global _offset
    wanted = int(t * _SPEED) % _PERIOD
    while _offset != wanted:
        _offset = (_offset + 1) % _PERIOD
        for y in _ROWS:
            # A column is lit if (x + lean + offset) % _PERIOD < _LIT.
            for first, color in ((0, _color), (_LIT, 0)):
                start = (first - _lean(y) - _offset) % _PERIOD
                for x in range(start, _end(y), _PERIOD):
                    s.px(x, y, color)
