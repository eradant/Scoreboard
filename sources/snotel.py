"""Snow depth and water content from the SNOTEL stations near the mountains.

The stations report daily, so "date" says which day the depth is from, and
"swe_date" the water content and its median. The two can differ.
"""

import config
from sources import (date_parts, field, last_four_days, newest, num,
                     require)

NAME = "snotel"
REFRESH_S = 6 * 60 * 60


def _stations():
    """(mountain key, station) for each mountain that has one."""
    return [(key, config.MOUNTAINS[key]["snotel"])
            for key in config.MOUNTAIN_KEYS if config.MOUNTAINS[key]["snotel"]]


def url(settings, now):
    return ("https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data"
            "?stationTriplets=" + ",".join(s for _, s in _stations())
            + "&elements=SNWD,WTEQ&duration=DAILY"
              "&beginDate={}&endDate={}".format(*last_four_days(now))
            + "&centralTendencyType=MEDIAN")


def _latest(reply, station, element):
    """The newest entry with a value for one station and element, or {}."""
    for block in reply:
        if isinstance(block, dict) and block.get("stationTriplet") == station:
            for series in field(block, "data", list):
                about = field(series, "stationElement", dict)
                if about.get("elementCode") == element:
                    return newest(field(series, "values", list)) or {}
    return {}


def parse(doc, settings):
    if not isinstance(doc, list):
        raise ValueError("expected a list of stations")
    data = {}
    for key, station in _stations():
        depth = _latest(doc, station, "SNWD")
        water = _latest(doc, station, "WTEQ")
        data[key] = {"depth": num(depth.get("value")),
                     "swe": num(water.get("value")),
                     "median": num(water.get("median")),
                     "date": date_parts(depth["date"]) if depth else None,
                     "swe_date": (date_parts(water["date"]) if water
                                  else None)}
    return require(any(v is not None for station in data.values()
                       for v in station.values()), data)
