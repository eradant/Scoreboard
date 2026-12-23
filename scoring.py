"""Which mountain is worth the drive on Saturday."""

import config
import snow
import timeutil

_NEAR = 6 * 3600  # how far from Saturday noon a freezing level may be


def ride(snow_in, drive_hours, freezing_ft, base_ft):
    """Inches of new snow, less 2 an hour of driving, less 5 for rain at the
    base. freezing_ft may be None, for not known."""
    rain = freezing_ft is not None and freezing_ft > base_ft
    return snow_in - 2 * drive_hours - (5 if rain else 0)


def _level(store, key, at, now):
    """The freezing level nearest at, or None if there is none within 6 hours."""
    if store.expired("freezing", now):
        return None
    near = [(abs(epoch - at), feet)
            for epoch, feet in store.get("freezing").get(key, ())
            if abs(epoch - at) <= _NEAR]
    return min(near)[1] if near else None


def rank(store, now):
    """[(key, snow_in, score)] for the coming Saturday, best first.

    The snow is that of the Thursday and Friday before. A mountain without
    both days has None for snow and score, and comes last.
    """
    ahead = timeutil.days_to_saturday(now)
    dates = [timeutil.date(now, ahead - 2), timeutil.date(now, ahead - 1)]
    noon = timeutil.noon(now) + ahead * timeutil.DAY
    ranked = []
    for place, key in enumerate(config.MOUNTAIN_KEYS):
        mountain = config.MOUNTAINS[key]
        days = snow.forecast(store, key)
        inches = score = None
        if all(date in days for date in dates):
            inches = sum(days[date][0] for date in dates)
            score = ride(inches, mountain["drive_h"],
                         _level(store, key, noon, now), mountain["base_ft"])
        # place keeps ties in config order: the board's sort does not.
        ranked.append((score is None, -(score or 0), place, key, inches, score))
    return [entry[3:] for entry in sorted(ranked)]
