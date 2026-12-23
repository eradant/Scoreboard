"""Daily average flow at Grants Pass over the past week."""

import config
from sources import date_parts, features, num, require

NAME = "river_week"
REFRESH_S = 6 * 60 * 60


def url(settings, now):
    return ("https://api.waterdata.usgs.gov/ogcapi/v0/collections/daily/items"
            "?f=json&skipGeometry=true&properties=time,value"
            "&monitoring_location_id=USGS-" + config.GRANTS_PASS
            + "&parameter_code=00060&statistic_id=00003&time=P8D&limit=10")


def parse(doc, settings):
    days = []
    for p in features(doc):
        cfs = num(p.get("value"), config.MAX_CFS)
        if cfs is not None and p.get("time"):
            days.append(date_parts(p["time"]) + (int(round(cfs)),))
    days.sort()  # the feed sends them in no particular order
    return require(days, days)
