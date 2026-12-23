"""Current flow, height and temperature at each Rogue River gauge.

Each gauge's "at" is the epoch of its newest reading, so that screens can tell
how old the values are.
"""

import config
import timeutil
from sources import features, num, require

NAME = "river"
REFRESH_S = 15 * 60

_FIELDS = {"00060": "cfs", "00065": "ft", "00010": "temp_f"}
# A gauge that has dropped out keeps reporting its last reading. Readings this
# far behind the newest one in the reply are left out.
_MAX_LAG = config.EXPIRE_SECONDS


def url(settings, now):
    return ("https://api.waterdata.usgs.gov/ogcapi/v0/collections/"
            "latest-continuous/items?f=json&skipGeometry=true"
            "&properties=monitoring_location_id,parameter_code,value,time"
            "&monitoring_location_id="
            + ",".join("USGS-" + gauge for gauge in config.GAUGES)
            + "&parameter_code=" + ",".join(_FIELDS) + "&limit=50")


def parse(doc, settings):
    readings = []  # (epoch, gauge, field, value)
    for p in features(doc):
        gauge = str(p.get("monitoring_location_id"))[len("USGS-"):]
        key = _FIELDS.get(p.get("parameter_code"))
        value = num(p.get("value"))
        if gauge in config.GAUGES and key and value is not None and p.get("time"):
            readings.append((timeutil.parse_iso(p["time"]), gauge, key, value))
    require(readings)
    newest_time = max(reading[0] for reading in readings)

    data = {gauge: dict.fromkeys(tuple(_FIELDS.values()) + ("at",))
            for gauge in config.GAUGES}
    for time, gauge, key, value in sorted(readings):
        if newest_time - time <= _MAX_LAG:
            if key == "cfs":
                value = int(round(value))
            elif key == "temp_f":
                value = value * 9 / 5 + 32  # USGS sends Celsius
            data[gauge][key] = value
            data[gauge]["at"] = time  # oldest first, so the newest stays
    return data
