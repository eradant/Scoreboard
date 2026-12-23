"""Air quality index at home."""

from sources import field, num, require

NAME = "air"
REFRESH_S = 30 * 60


def url(settings, now):
    return ("https://air-quality-api.open-meteo.com/v1/air-quality?latitude="
            + settings["HOME_LAT"] + "&longitude=" + settings["HOME_LON"]
            + "&current=us_aqi")


def parse(doc, settings):
    aqi = num(field(doc, "current", dict).get("us_aqi"))
    require(aqi is not None)
    return {"aqi": int(round(aqi))}
