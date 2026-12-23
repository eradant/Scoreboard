"""National Weather Service forecast for the Rogue at Grants Pass."""

import config
import timeutil
from sources import field, num, require

NAME = "river_forecast"
REFRESH_S = 60 * 60


def url(settings, now):
    return ("https://api.water.noaa.gov/nwps/v1/gauges/" + config.GRANTS_PASS
            + "/stageflow/forecast")


def parse(doc, settings):
    points = []
    for point in field(doc, "data", list):
        if not isinstance(point, dict):
            continue
        ft = num(point.get("primary"))
        kcfs = num(point.get("secondary"))
        if ft is not None and kcfs is not None and point.get("validTime"):
            points.append((timeutil.parse_iso(point["validTime"]), ft,
                           int(round(kcfs * 1000))))
    points.sort()
    return require(points, points)
