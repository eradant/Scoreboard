"""Snow that fell on each mountain: (last 24 hours, last 3 days or None)."""

from sources import field, mountain_replies, mountain_url, require, rows

NAME = "recent_snow"
REFRESH_S = 60 * 60


def url(settings, now):
    return mountain_url("hourly=snowfall&past_hours=72&forecast_hours=0")


def _total(hourly, hours):
    """Inches in the last so many hours, or None if none has a figure."""
    # Trim before dropping nulls, so a gap never pulls in an older hour.
    last = {name: field(hourly, name, list)[-hours:]
            for name in ("time", "snowfall")}
    inches = [row[1] for row in rows(last, "snowfall")]
    return sum(inches) if inches else None


def parse(doc, settings):
    data = {}
    for key, reply in mountain_replies(doc):
        hourly = field(reply, "hourly", dict)
        day = _total(hourly, 24)
        if day is not None:
            enough = len(field(hourly, "time", list)) >= 72
            data[key] = (day, _total(hourly, 72) if enough else None)
    return require(data, data)
