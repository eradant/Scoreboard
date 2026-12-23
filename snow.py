"""What the snow screens share: each mountain's readings and whose turn it is."""

import config
import timeutil


def forecast(store, key):
    """{(year, month, day): (snow_in, hi, lo, code)}; days can be missing."""
    rows = (store.get("mountains") or {}).get(key, ())
    return {tuple(row[:3]): tuple(row[3:]) for row in rows}


def recent_snow(store, key, now):
    """Inches in the last 24 hours, or None if that is not known."""
    if store.expired("recent_snow", now):
        return None
    return store.get("recent_snow").get(key)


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
