"""What the snow screens share: each mountain's readings and whose turn it is."""

import math

import config
import gfx
import pictures
import timeutil

_FAINT = gfx.eye(0x8D9CC4)  # snow falling further off
_BANK = [gfx.eye(gfx.mix(0xFFFFFF, 0x6F8FD0, k / 7)) for k in range(8)]


def forecast(store, key):
    """{(year, month, day): (snow_in, hi, lo, code)}; days can be missing."""
    rows = (store.get("mountains") or {}).get(key, ())
    return {tuple(row[:3]): tuple(row[3:]) for row in rows}


def recent_snow(store, key, now):
    """Inches in the last 24 hours, or None if that is not known."""
    if store.expired("recent_snow", now):
        return None
    return store.get("recent_snow").get(key, (None, None))[0]


def three_days(store, key, now):
    """Inches in the last 72 hours, or None if that is not known."""
    if store.expired("recent_snow", now):
        return None
    return store.get("recent_snow").get(key, (None, None))[1]


def ground(store, key, now):
    """(depth, change) in inches at the nearest station; either can be None,
    and change always is where the station does not give it."""
    source = "snotel" if config.MOUNTAINS[key]["snotel"] else "shasta"
    if store.expired(source, now):
        return None, None
    reading = store.get(source)
    if source == "snotel":
        reading = reading.get(key)
    if reading is None or not current(reading["date"], now):
        return None, None
    return reading["depth"], reading.get("change")


def five_day_total(store, key, now):
    """Inches forecast for the five days after today, or None if any of the
    days is missing."""
    days = forecast(store, key)
    dates = [timeutil.date(now, ahead) for ahead in range(1, 6)]
    if any(date not in days for date in dates):
        return None
    return sum(days[date][0] for date in dates)


def current(date, now):
    """True if a station's date is no more than two days old."""
    return date is not None and tuple(date) in [
        timeutil.date(now, -ago) for ago in range(3)]


def inches(amount):
    """Whole inches with the inch mark, or "--"."""
    return "--" if amount is None else '%d"' % int(amount + 0.5)


def next_mountain(key, store):
    """The mountain after key that has a forecast; None starts at the first."""
    keys = config.MOUNTAIN_KEYS
    start = 0 if key is None else keys.index(key) + 1
    for step in range(len(keys)):
        candidate = keys[(start + step) % len(keys)]
        if forecast(store, candidate):
            return candidate
    return keys[start % len(keys)]


def bank(s, x, top, shades=_BANK, each=2):
    """A column of lying snow from top, which need not be whole, to the foot
    of the panel. each is how many rows a shade fills."""
    top = max(0, math.ceil(top))
    for y in range(top, gfx.HEIGHT):
        # Every other pixel is a step ahead, to blend the shades.
        k = (y - top + (x + y) % 2) // each
        s.px(x, y, shades[min(k, len(shades) - 1)])


def lumps(x):
    """A gentle unevenness from -1 to 1 for the top of a snowbank."""
    return math.sin(x * 0.7) * 0.5 + math.sin(x * 0.31 + 2) * 0.5


def falling(t, count, words, height=gfx.HEIGHT):
    """Points of falling snow that keep clear of the words."""
    return [(x, y, pictures.WHITE if rgb == gfx.WHITE else _FAINT)
            for x, y, rgb in gfx.flakes(t, count, 0, height)
            if not words.covers(x, y)]


class Turns:
    """For a screen that shows one mountain at a time, a new one each turn."""

    def __init__(self):
        self.key = None

    def advance(self, store):
        self.key = next_mountain(self.key, store)

    def shown(self, store):
        """The mountain to draw; drawing it again does not move on."""
        if self.key is not None and forecast(store, self.key):
            return self.key
        return next_mountain(self.key, store)
