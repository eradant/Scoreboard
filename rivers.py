"""What the river screens share."""

import config
import timeutil

_FIELDS = ("cfs", "ft", "temp_f")


def reading(store, gauge, now):
    """A gauge's {"cfs", "ft", "temp_f"}, all None if it is old or missing."""
    if not store.expired("river", now):
        data = store.get("river")[gauge]
        if data["at"] is not None and now - data["at"] <= config.EXPIRE_SECONDS:
            return data
    return dict.fromkeys(_FIELDS)


def noon(now):
    """Today's local noon, give or take the hour of a clock change."""
    hour, minute = timeutil.local(now)[3:5]
    return now - hour * 3600 - minute * 60 + timeutil.DAY // 2


def past_days(store, now, count):
    """[(days ago, mean cfs)] of the last count days there are, oldest first."""
    if store.expired("river_week", now):
        return []
    flows = {(year, month, day): cfs
             for year, month, day, cfs in store.get("river_week")}
    days = []
    for ago in range(count, 0, -1):
        date = timeutil.local(noon(now) - ago * timeutil.DAY)[:3]
        if date in flows:
            days.append((ago, flows[date]))
    return days


def commas(number):
    """A flow with thousands separators, or "--" if there is none."""
    if number is None:
        return "--"
    digits, grouped = "%d" % abs(number), ""
    while len(digits) > 3:
        digits, grouped = digits[:-3], "," + digits[-3:] + grouped
    return ("-" if number < 0 else "") + digits + grouped


def curve(points, x):
    """The value at x of straight lines through [(x, value)] sorted by x.

    Beyond the ends it stays at the end value.
    """
    left = points[0]
    for right in points:
        if x <= right[0]:
            if right[0] == left[0]:
                return right[1]
            k = max(0, (x - left[0]) / (right[0] - left[0]))
            return left[1] + (right[1] - left[1]) * k
        left = right
    return left[1]


def chart(values, bottom, rise):
    """A function from a flow to its row in a chart rise rows high.

    The range is at least a quarter of the highest flow, so that a steady
    river looks steady.
    """
    low, high = min(values), max(values)
    span = max(high - low, high * 0.25, 1)
    base = low - (span - (high - low)) / 2 - span * 0.05
    return lambda value: int(bottom - (value - base) / (span * 1.1) * rise
                             + 0.5)
