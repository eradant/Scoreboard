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
    """[(epoch, ft, cfs)], either of ft and cfs None if it is missing."""
    points = []
    for point in field(doc, "data", list):
        if not isinstance(point, dict):
            continue
        ft = num(point.get("primary"), config.MAX_STAGE_FT)
        kcfs = num(point.get("secondary"), config.MAX_CFS // 1000)
        if (ft, kcfs) != (None, None) and point.get("validTime"):
            cfs = None if kcfs is None else int(round(kcfs * 1000))
            points.append((timeutil.parse_iso(point["validTime"]), ft, cfs))
    points.sort(key=lambda point: point[0])  # None cannot be compared
    return require(points, points)
