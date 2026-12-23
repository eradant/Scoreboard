"""What the river screens share."""

import config
import timeutil

_FIELDS = ("cfs", "ft", "temp_f")


def reading(store, gauge, now):
    """A gauge's {"cfs", "ft", "temp_f"}, all None if it is old or missing."""
    if not store.expired("river", now):
        data = store.get("river")[gauge]
        age = None if data["at"] is None else timeutil.age(data["at"], now)
        if age is not None and age <= config.EXPIRE_SECONDS:
            return data
    return dict.fromkeys(_FIELDS)


def past_days(store, now, count):
    """[(days ago, mean cfs)] of the last count days there are, oldest first."""
    if store.expired("river_week", now):
        return []
    flows = {(year, month, day): cfs
             for year, month, day, cfs in store.get("river_week")}
    days = []
    for ago in range(count, 0, -1):
        date = timeutil.date(now, -ago)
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


def chart(values, bottom, rise):
    """A function from a flow to its row in a chart rise rows high.

    A flow outside the chart gets its top or bottom row. The range is
    at least a quarter of the highest flow, so that a steady river looks steady.
    """
    low, high = min(values), max(values)
    span = max(high - low, high * 0.25, 1)
    base = low - (span - (high - low)) / 2 - span * 0.05

    def row(value):
        up = (value - base) / (span * 1.1) * rise
        return int(bottom - min(max(up, 0), rise) + 0.5)

    return row
