"""Height of the rain or snow line over each mountain, every six hours."""

from sources import (field, local_epoch, mountain_replies, mountain_url,
                     require, rows)

NAME = "freezing"
REFRESH_S = 60 * 60


def url(settings, now):
    return mountain_url("hourly=freezing_level_height"
                        "&temporal_resolution=hourly_6&forecast_days=8")


def parse(doc, settings):
    data = {}
    for key, reply in mountain_replies(doc):
        hourly = field(reply, "hourly", dict)
        levels = [(local_epoch(time, reply), feet)
                  for time, feet in rows(hourly, "freezing_level_height")]
        if levels:
            data[key] = levels
    return require(data, data)
