"""Snow that fell on each mountain in the last 24 hours."""

from sources import field, mountain_replies, mountain_url, require, rows

NAME = "recent_snow"
REFRESH_S = 60 * 60


def url(settings, now):
    return mountain_url("hourly=snowfall&past_hours=24&forecast_hours=0")


def parse(doc, settings):
    data = {}
    for key, reply in mountain_replies(doc):
        hourly = field(reply, "hourly", dict)
        # Trim before dropping nulls, so a gap never pulls in an older hour.
        last_day = {name: field(hourly, name, list)[-24:]
                    for name in ("time", "snowfall")}
        inches = [row[1] for row in rows(last_day, "snowfall")]
        if inches:
            data[key] = sum(inches)
    return require(data, data)
