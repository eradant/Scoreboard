"""Road reports from Oregon TripCheck for the ways to Mt Shasta and Mt Ashland.

Needs a free key, sent in a header and never in the address. A road with no
readable report is left out.
"""

import timeutil
from sources import field, num, require

NAME = "roads"
REFRESH_S = 15 * 60

# Siskiyou Summit southbound, on I-5 to Shasta, and the Mt Ashland ski road.
_STATIONS = {70: "shasta", 72: "ashland"}
_SNOW = (7, 8)  # weather-id: flurries, and hard or continuous snow


def url(settings, now):
    return ("https://api.odot.state.or.us/tripcheck/RW/Reports?StationId="
            + ",".join(str(station) for station in sorted(_STATIONS)))


def headers(settings):
    return {"Ocp-Apim-Subscription-Key": settings["TRIPCHECK_KEY"]}


def _part(report, group, name):
    """report[group][name], or None if either is not there."""
    block = report.get(group)
    return block.get(name) if isinstance(block, dict) else None


def _epoch(text):
    try:
        return timeutil.parse_iso(text)
    except ValueError:
        return None


def _road(report):
    """What one station says, or None if it does not say when."""
    at = _epoch(report.get("entry-time"))
    if at is None:
        return None
    celsius = num(report.get("air-temperature"))
    surface = num(_part(report, "road-conditions", "road-cond-id"))
    chains = _part(report, "driving-restriction", "restriction-id")
    return {
        "temp_f": None if celsius is None else celsius * 9 / 5 + 32,
        "surface": None if surface is None else int(surface),
        "chains": chains if isinstance(chains, str) else None,
        "snowing": num(_part(report, "weather-conditions",
                             "weather-id")) in _SNOW,
        "at": at,
        "until": _epoch(report.get("expiry-time")),
    }


def parse(doc, settings):
    """{"shasta" or "ashland": {"temp_f", "surface", "chains", "snowing",
    "at", "until"}}. Any value but "snowing" and "at" can be None."""
    roads = {}
    for report in field(doc, "road-weather-reports", list):
        if isinstance(report, dict):
            key = _STATIONS.get(num(report.get("station-id")))
            road = _road(report) if key else None
            if road:
                roads[key] = road
    return require(roads, roads)
