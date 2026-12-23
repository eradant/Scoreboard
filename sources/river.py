"""Current flow, height and temperature at each Rogue River gauge.

Each gauge's "at" is the epoch of the oldest value kept for it, so that screens
can tell how old every value is. A field that has fallen behind the gauge's
others, such as a flow that stopped while the temperature goes on, is None.
"""

import config
import timeutil
from sources import features, num, require

NAME = "river"
REFRESH_S = 15 * 60

_FIELDS = {"00060": "cfs", "00065": "ft", "00010": "temp_f"}
_MOST = {"cfs": config.MAX_CFS, "ft": config.MAX_STAGE_FT}
# A gauge that has dropped out keeps reporting its last reading. Readings this
# far behind the newest one in the reply are left out.
_MAX_LAG = config.EXPIRE_SECONDS
# How far a field may trail the newest one at the same gauge.
_MAX_SPREAD = 3 * 3600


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
        value = num(p.get("value"), _MOST.get(key))
        if gauge in config.GAUGES and key and value is not None and p.get("time"):
            readings.append((timeutil.parse_iso(p["time"]), gauge, key, value))
    require(readings)
    newest_time = max(reading[0] for reading in readings)

    latest = {}  # (gauge, field) -> (epoch, value)
    for time, gauge, key, value in sorted(readings):  # so the newest stays
        if newest_time - time <= _MAX_LAG:
            latest[gauge, key] = (time, value)
    gauge_newest = {}
    for (gauge, _), (time, _) in latest.items():
        gauge_newest[gauge] = max(time, gauge_newest.get(gauge, time))

    data = {gauge: dict.fromkeys(tuple(_FIELDS.values()) + ("at",))
            for gauge in config.GAUGES}
    for (gauge, key), (time, value) in latest.items():
        if gauge_newest[gauge] - time > _MAX_SPREAD:
            continue
        if key == "cfs":
            value = int(round(value))
        elif key == "temp_f":
            value = value * 9 / 5 + 32  # USGS sends Celsius
        data[gauge][key] = value
        at = data[gauge]["at"]
        data[gauge]["at"] = time if at is None else min(at, time)
    return data
