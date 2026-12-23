"""Coming space station passes over home."""

import timeutil
from sources import field, num, require

NAME = "passes"
REFRESH_S = 6 * 60 * 60


def url(settings, now):
    return ("https://api.g7vrd.co.uk/v1/satellite-passes/25544/"
            + settings["HOME_LAT"] + "/" + settings["HOME_LON"]
            + ".json?minelevation=20&hours=48")


def parse(doc, settings):
    found = []
    for item in field(doc, "passes", list):
        if not isinstance(item, dict):
            continue
        height = num(item.get("max_elevation"))
        if height is None or not item.get("start") or not item.get("end"):
            continue
        start = timeutil.parse_iso(item["start"])
        seconds = timeutil.parse_iso(item["end"]) - start
        found.append((start, (seconds + 30) // 60, int(round(height))))
    found.sort()
    return require(found, found)
