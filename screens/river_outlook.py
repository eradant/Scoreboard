"""Where the river forecast says the Rogue is going, with a chart."""

import math

import config
import gfx
import rivers
import timeutil

NAME = "river_outlook"
NEEDS = ("river_forecast",)
USES = ("river", "river_week")
STILL = True

_AHEAD = 72 * 3600  # how far the headline looks
_NOW_X = 30
_PER_DAY = 18.4  # columns
_BOTTOM = 58
_RISE = 28
_PAST_FILL = 0x0049B6
_FUTURE_FILL = 0x002449
_DIVIDER = 0x6D6D6D


def headline(forecast, current, now):
    """(word, cfs, epoch) for the next 72 hours.

    RISING gives the peak and FALLING the low; STEADY gives the current flow
    and no time. A coming rise is reported even if a fall comes first. The
    word is None, with the current flow, if there is no current flow or the
    forecast has nothing for those hours.
    """
    ahead = [(cfs, epoch) for epoch, _, cfs in forecast
             if now <= epoch <= now + _AHEAD]
    if current is None or not ahead:
        return None, current, None
    # In whole numbers, so that exactly 1.2 and 0.8 times count.
    peak, at = max(ahead, key=lambda point: point[0])
    if peak > current and peak * 5 >= current * 6:
        return "RISING", peak, at
    low, at = min(ahead, key=lambda point: point[0])
    if low < current and low * 5 <= current * 4:
        return "FALLING", low, at
    return "STEADY", current, None


def _first_ahead(forecast, now):
    """The flow of the first point from now on, if it is within 12 hours."""
    for epoch, _, cfs in forecast:  # oldest first
        if epoch >= now:
            return cfs if epoch - now <= config.EXPIRE_SECONDS else None
    return None


def _x(epoch, now):
    return _NOW_X + (epoch - now) / timeutil.DAY * _PER_DAY


def _arrow(s, rising, rgb):
    for i in range(4):
        s.rect(121 - i, 2 + i if rising else 8 - i, 1 + 2 * i, 1, rgb)
    s.rect(120, 6 if rising else 2, 3, 3, rgb)


def _number(s, cfs, when, rgb):
    """The flow in large figures, with its unit and time kept clear of it."""
    width = s.text(rivers.commas(cfs), 3, 12, rgb, 2)
    unit = max(60, 6 + width)
    right = 126 - s.width(when) - 2 if when else 126
    if unit + s.width("CFS") <= right:
        s.text("CFS", unit, 19, gfx.DIM)
        if when:
            s.text(when, 126, 16, gfx.SUN, 1, 1)
    else:  # a flood: the time goes small, above the unit
        s.text("CFS", 126, 20, gfx.DIM, 1, 1)
        if when:
            s.text(when, 126, 13, gfx.SUN, 0, 1)


def _day_labels(s, now):
    clear_of_now = _NOW_X + s.width("NOW", 0) / 2 + 2
    for day in range(7):
        noon = rivers.noon(now) + day * timeutil.DAY
        label = timeutil.WEEKDAYS[timeutil.local(noon)[5]]
        x, half = _x(noon, now), s.width(label, 0) / 2
        if x - half >= clear_of_now and x + half <= gfx.WIDTH:
            s.text(label, x, 59, gfx.DIM, 0, 0.5)


def _chart(s, store, now, forecast, measured, current):
    """Measured flow as a solid line, then the forecast dotted from now."""
    past = [(_x(rivers.noon(now) - ago * timeutil.DAY, now), cfs)
            for ago, cfs in rivers.past_days(store, now, 3)]
    if measured is not None:
        past.append((_NOW_X, measured))
    future = [(_x(epoch, now), cfs) for epoch, _, cfs in forecast
              if epoch > now]
    if current is not None:
        future.insert(0, (_NOW_X, current))
    # The scale takes in only what is on the panel.
    values = [cfs for x, cfs in past + future if 0 <= x < gfx.WIDTH]
    if past:
        values.append(rivers.curve(past, 0))
    row = rivers.chart(values or [0], _BOTTOM, _RISE)

    # Neither line goes beyond its own first and last point.
    if past:
        for x in range(max(0, math.ceil(past[0][0])),
                       min(_NOW_X, int(past[-1][0]) + 1)):
            y = row(rivers.curve(past, x))
            s.rect(x, y + 1, 1, _BOTTOM - y, _PAST_FILL)
            s.px(x, y, gfx.ICE)
    if future:
        for x in range(max(_NOW_X, math.ceil(future[0][0])),
                       min(gfx.WIDTH, int(future[-1][0]) + 1)):
            y = row(rivers.curve(future, x))
            for j in range(y + 1, _BOTTOM + 1):
                if (x + j) % 2:
                    s.px(x, j, _FUTURE_FILL)
            if x % 3:
                s.px(x, y, gfx.HOT)

    s.rect(_NOW_X, 30, 1, _BOTTOM + 1 - 30, _DIVIDER)
    s.text("NOW", _NOW_X, 59, gfx.DIM, 0, 0.5)
    _day_labels(s, now)


def draw(s, store, now):
    s.clear()
    forecast = store.get("river_forecast")
    measured = rivers.reading(store, config.GRANTS_PASS, now)["cfs"]
    current = measured
    if current is None:
        current = _first_ahead(forecast, now)
    word, cfs, at = headline(forecast, current, now)
    when = ""
    if at is not None:
        hour, _, weekday = timeutil.local(at)[3:]
        when = "%s %d %s" % (timeutil.WEEKDAYS[weekday], hour % 12 or 12,
                             "AM" if hour < 12 else "PM")
    rgb = gfx.HOT if word == "RISING" else gfx.ICE
    s.text("ROGUE " + word if word else "THE ROGUE", 3, 2, gfx.WHITE)
    if word in ("RISING", "FALLING"):
        _arrow(s, word == "RISING", rgb)
    _number(s, cfs, when, rgb)
    _chart(s, store, now, forecast, measured, current)


def tick(s, store, now, t):
    pass
