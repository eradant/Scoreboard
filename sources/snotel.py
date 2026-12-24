"""Snow depth and water content from the SNOTEL stations near the mountains.

The stations report daily, so "date" says which day the depth is from, and
"swe_date" the water content and its median. The two can differ. "change" is how
many inches deeper it is than the day before, less than 0 when it settles.
"""

import config
import timeutil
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


def _entries(reply, station, element):
    """The dated entries of one station and element."""
    for block in reply:
        if isinstance(block, dict) and block.get("stationTriplet") == station:
            for series in field(block, "data", list):
                about = field(series, "stationElement", dict)
                if about.get("elementCode") == element:
                    return field(series, "values", list)
    return []


def _change(entries, latest):
    """Latest less the day before, or None if that day has no value."""
    if not latest:
        return None
    noon = timeutil.parse_iso(latest["date"][:10] + "T12:00")
    before = newest([entry for entry in entries if isinstance(entry, dict)
                     and entry.get("date") != latest["date"]])
    if (before is None or noon - timeutil.parse_iso(before["date"][:10] + "T12:00")
            != timeutil.DAY):
        return None
    return latest["value"] - before["value"]


def parse(doc, settings):
    if not isinstance(doc, list):
        raise ValueError("expected a list of stations")
    data = {}
    for key, station in _stations():
        depths = _entries(doc, station, "SNWD")
        depth = newest(depths) or {}
        water = newest(_entries(doc, station, "WTEQ")) or {}
        data[key] = {"depth": num(depth.get("value")),
                     "change": _change(depths, depth),
                     "swe": num(water.get("value")),
                     "median": num(water.get("median")),
                     "date": date_parts(depth["date"]) if depth else None,
                     "swe_date": (date_parts(water["date"]) if water
                                  else None)}
    return require(any(v is not None for station in data.values()
                       for v in station.values()), data)
