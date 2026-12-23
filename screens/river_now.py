"""The Rogue at Grants Pass now, over the water of the past week."""

import config
import gfx
import rivers
import tables
import timeutil

NAME = "river_now"
NEEDS = ("river",)
USES = ("river_week",)

_MONTH_DAYS = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
_SHALLOW = 0x0049B6
_DEEP = 0x002492
_FLECK = 0x49B6FF
_DAYS = 7  # how far back the water goes; now is at the right edge
_BOTTOM = 52  # row of the lowest flow drawn
_RISE = 10
_FLECK_ROWS = range(45, gfx.HEIGHT, 4)
_APART = 23  # columns from one fleck to the next
_LENGTH = 3
_SPEED = 9  # columns a second

_dots = gfx.Dots()
_surface = {}  # column -> row of the water's surface
_shift = None  # how far the flecks have moved


def median_cfs(month, day):
    """The median flow at Grants Pass on that date."""
    return tables.MEDIAN_CFS[sum(_MONTH_DAYS[:month - 1]) + day - 1]


def percent_of_normal(cfs, month, day):
    median = median_cfs(month, day)
    return (cfs * 100 + median // 2) // median


def _water(s, store, now, cfs):
    """The past week's flow as the surface of the river."""
    _surface.clear()
    points = [((_DAYS - ago) * (gfx.WIDTH - 1) / _DAYS, flow)
              for ago, flow in rivers.past_days(store, now, _DAYS)]
    if cfs is not None:
        points.append((gfx.WIDTH - 1, cfs))
    if len(points) < 2:  # one reading says nothing about the week
        return
    row = rivers.chart([flow for _, flow in points], _BOTTOM, _RISE)
    first, last = points[0][0], points[-1][0]
    for x in range(gfx.WIDTH):
        if first - 0.5 <= x <= last + 0.5:
            y = _surface[x] = row(rivers.curve(points, x))
            s.px(x, y, gfx.WHITE)
            s.rect(x, y + 1, 1, 5, _SHALLOW)
            s.rect(x, y + 6, 1, gfx.HEIGHT, _DEEP)
    s.text("PAST 7 DAYS", 126, 31, gfx.DIM, 0, 1)


def _flecks(shift):
    points = []
    for y in _FLECK_ROWS:
        start = (shift - y * 5) % _APART - _APART
        for left in range(start, gfx.WIDTH, _APART):
            for x in range(left, left + _LENGTH):
                if x in _surface and y > _surface[x]:
                    points.append((x, y, _FLECK))
    return points


def draw(s, store, now):
    global _shift
    s.clear()
    _dots.forget()
    data = rivers.reading(store, config.GRANTS_PASS, now)
    cfs, ft, temp_f = data["cfs"], data["ft"], data["temp_f"]
    s.text("ROGUE AT GRANTS PASS", 64, 2, gfx.WHITE, 1, 0.5)
    width = s.text(rivers.commas(cfs), 3, 13, gfx.ICE, 2)
    s.text("CFS", 6 + width, 20, gfx.DIM)
    s.text("-- FT" if ft is None else "%.1f FT" % ft, 126, 12, gfx.WHITE, 1, 1)
    s.text("--°F" if temp_f is None else "%d°F" % round(temp_f), 126, 21,
           gfx.SUN, 1, 1)
    percent = "--"
    if cfs is not None:
        percent = percent_of_normal(cfs, *timeutil.local(now)[1:3])
        percent = "999+" if percent > 999 else "%d" % percent
    s.text(percent + "% OF NORMAL", 3, 31, gfx.HOT, 0)
    _water(s, store, now, cfs)
    _shift = None
    tick(s, store, now, 0)


def tick(s, store, now, t):
    global _shift
    shift = int(t * _SPEED)
    if shift != _shift:
        _shift = shift
        _dots.move(s, _flecks(shift))
