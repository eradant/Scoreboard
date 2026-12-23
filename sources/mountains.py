"""Ten days of snow and temperature for each mountain, from two days ago."""

from sources import (date_parts, field, mountain_replies, mountain_url,
                     require, rows)

NAME = "mountains"
REFRESH_S = 60 * 60

_DAILY = ("snowfall_sum", "temperature_2m_max", "temperature_2m_min",
          "weather_code")


def url(settings, now):
    return mountain_url("daily=" + ",".join(_DAILY)
                        + "&past_days=2&forecast_days=8")


def parse(doc, settings):
    data = {}
    for key, reply in mountain_replies(doc):
        days = [date_parts(row[0]) + row[1:]
                for row in rows(field(reply, "daily", dict), *_DAILY)]
        if days:
            data[key] = days
    return require(data, data)
