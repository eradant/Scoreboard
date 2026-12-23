"""Weather around home: now, the next 24 hours, today's high and low."""

from sources import (OPEN_METEO, OPEN_METEO_UNITS, field, local_epoch, num,
                     require, rows)

NAME = "home"
REFRESH_S = 15 * 60

_CURRENT = (("temp", "temperature_2m"), ("feels", "apparent_temperature"),
            ("code", "weather_code"), ("wind_mph", "wind_speed_10m"),
            ("wind_dir", "wind_direction_10m"), ("cloud", "cloud_cover"))
_HOURLY = ("temperature_2m", "snowfall", "precipitation", "wind_speed_10m",
           "cloud_cover")


def url(settings, now):
    return (OPEN_METEO + "latitude=" + settings["HOME_LAT"]
            + "&longitude=" + settings["HOME_LON"]
            + "&current=temperature_2m,apparent_temperature,weather_code,"
              "wind_speed_10m,wind_direction_10m,cloud_cover"
              "&hourly=" + ",".join(_HOURLY)
            + "&forecast_hours=24"
              "&daily=temperature_2m_max,temperature_2m_min,sunrise,sunset"
              "&forecast_days=1" + OPEN_METEO_UNITS)


def parse(doc, settings):
    current = field(doc, "current", dict)
    data = {key: num(current.get(name)) for key, name in _CURRENT}
    daily = field(doc, "daily", dict)
    for key, name in (("hi", "temperature_2m_max"), ("lo", "temperature_2m_min")):
        series = field(daily, name, list)
        data[key] = num(series[0]) if series else None
    complete = None not in data.values()
    data["hours"] = [
        (local_epoch(row[0], doc),) + row[1:]
        for row in rows(field(doc, "hourly", dict), *_HOURLY)
    ]
    return require(complete and data["hours"], data)
