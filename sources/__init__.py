"""One module per web source, and what they share.

Each module has NAME, REFRESH_S, url(settings, now) and parse(doc, settings),
and headers(settings) if the request needs its own. A KeyError from url or
headers means a setting is missing, and the source is not used. parse takes a decoded JSON reply and raises ValueError if nothing in it is
usable, so that the caller keeps its last good data.
"""

import config
import timeutil

_MISSING = -999  # feeds write -999, -9999 or -999999 for no reading

OPEN_METEO = "https://api.open-meteo.com/v1/forecast?"
OPEN_METEO_UNITS = ("&temperature_unit=fahrenheit&wind_speed_unit=mph"
                    "&precipitation_unit=inch&timezone=America%2FLos_Angeles")


def num(value, most=None):
    """The value as a number, or None if it is missing or over most, which is
    more than could be true. Takes strings too."""
    if isinstance(value, str):
        try:
            value = float(value)
        except ValueError:
            return None
    if not isinstance(value, (int, float)) or value <= _MISSING:
        return None
    if value != value or value == float("inf"):  # NaN is not equal to itself
        return None
    if most is not None and value > most:
        return None
    return value


def field(doc, key, kind):
    """doc[key], which must be there and be of that type."""
    value = doc.get(key) if isinstance(doc, dict) else None
    if not isinstance(value, kind):
        raise ValueError("no " + key)
    return value


def require(usable, result=None):
    """result, unless nothing usable went into it."""
    if not usable:
        raise ValueError("nothing usable")
    return result


def rows(block, *names):
    """(time, value, ...) for each time at which every named value is there.

    block is an Open-Meteo "hourly" or "daily" object.
    """
    times = field(block, "time", list)
    series = [field(block, name, list) for name in names]
    for i, time in enumerate(times):
        values = [num(s[i]) if i < len(s) else None for s in series]
        if time and None not in values:
            yield (time,) + tuple(values)


def local_epoch(text, reply):
    """UTC epoch of an Open-Meteo local time."""
    offset = field(reply, "utc_offset_seconds", int)
    return timeutil.parse_iso(text) - offset


def mountain_url(query):
    places = [config.MOUNTAINS[key] for key in config.MOUNTAIN_KEYS]
    return "{}latitude={}&longitude={}&elevation={}&{}{}".format(
        OPEN_METEO,
        ",".join("%.2f" % m["lat"] for m in places),
        ",".join("%.2f" % m["lon"] for m in places),
        ",".join(str(m["elevation"]) for m in places),
        query, OPEN_METEO_UNITS)


def mountain_replies(doc):
    """(key, reply) pairs; the reply lists mountains in the order asked."""
    if not isinstance(doc, list) or len(doc) != len(config.MOUNTAIN_KEYS):
        raise ValueError("expected one reply per mountain")
    return zip(config.MOUNTAIN_KEYS, doc)


def features(doc):
    """The "properties" of each feature in a GeoJSON reply."""
    for feature in field(doc, "features", list):
        if isinstance(feature, dict):
            properties = feature.get("properties")
            if isinstance(properties, dict):
                yield properties


def _date(epoch):
    return "%04d-%02d-%02d" % timeutil.local(epoch)[:3]


def last_four_days(now):
    """(first, last) dates as YYYY-MM-DD, today included."""
    return _date(now - 3 * timeutil.DAY), _date(now)


def date_parts(text):
    """(year, month, day) from "2026-12-19", with or without a time."""
    if not isinstance(text, str):
        raise ValueError("date is not a string")
    parts = text.replace("T", " ").split(" ")[0].split("-")
    if len(parts) != 3:
        raise ValueError("bad date " + text)
    return tuple(int(part) for part in parts)


def newest(entries):
    """The latest dated entry that has a value, or None."""
    best = None
    for entry in entries:
        if (isinstance(entry, dict) and entry.get("date")
                and num(entry.get("value")) is not None):
            if best is None or date_parts(entry["date"]) > date_parts(best["date"]):
                best = entry
    return best
