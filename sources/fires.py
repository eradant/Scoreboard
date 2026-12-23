"""Wildfires burning within range of home."""

import math

import config
from sources import field, num, require

NAME = "fires"
REFRESH_S = 30 * 60

_MILES_PER_DEGREE = 69.09
_COMPASS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
# Enough for any fire season here. The order only decides what is left out if
# there are ever more; the reply says when that happens.
_RECORDS = 100
_KEEP = 10  # the nearest fires, for the radar; the screen names two
# Wildfires that are not fully contained and not known to be under an acre.
# Filtered by the server so that others cannot use up the few records asked for.
_WHERE = ("IncidentTypeCategory%3D%27WF%27"
          "%20AND%20%28PercentContained%20IS%20NULL"
          "%20OR%20PercentContained%3C100%29"
          "%20AND%20%28IncidentSize%20IS%20NULL%20OR%20IncidentSize%3E%3D1%29")


def url(settings, now):
    return ("https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/"
            "WFIGS_Incident_Locations_Current/FeatureServer/0/query"
            "?where=" + _WHERE
            + "&geometry=" + settings["HOME_LON"] + "," + settings["HOME_LAT"]
            + "&geometryType=esriGeometryPoint&inSR=4326&outSR=4326"
              "&spatialRel=esriSpatialRelIntersects"
              "&distance=" + str(config.FIRE_RADIUS_MILES)
            + "&units=esriSRUnit_StatuteMile"
              "&outFields=IncidentName,IncidentSize,PercentContained"
              "&returnGeometry=true&geometryPrecision=3"
              "&orderByFields=IncidentSize+DESC"
              "&resultRecordCount=" + str(_RECORDS) + "&f=json")


def _miles_and_bearing(lat, lon, to_lat, to_lon):
    """Flat-earth distance and direction, close enough within 75 miles."""
    north = (to_lat - lat) * _MILES_PER_DEGREE
    east = (to_lon - lon) * _MILES_PER_DEGREE * math.cos(math.radians(lat))
    degrees = math.degrees(math.atan2(east, north)) % 360
    return (int(round(math.sqrt(north * north + east * east))),
            _COMPASS[int((degrees + 22.5) // 45) % 8])


def parse(doc, settings):
    """{"count", "capped", "nearest"}: how many fires, whether the server had
    more than it sent, and the nearest of them."""
    found = field(doc, "features", list)
    lat = float(settings["HOME_LAT"])
    lon = float(settings["HOME_LON"])
    readable = 0
    fires = []
    for feature in found:
        if not isinstance(feature, dict):
            continue
        about = feature.get("attributes")
        place = feature.get("geometry")
        if not isinstance(about, dict) or not isinstance(place, dict):
            continue
        x = num(place.get("x"))
        y = num(place.get("y"))
        if x is None or y is None:
            continue
        readable += 1
        acres = num(about.get("IncidentSize"))
        held = num(about.get("PercentContained"))
        if (held is not None and held >= 100) or (acres is not None and acres < 1):
            continue
        miles, bearing = _miles_and_bearing(lat, lon, y, x)
        fires.append({"name": str(about.get("IncidentName") or "UNNAMED"),
                      "acres": acres, "held": held,
                      "miles": miles, "bearing": bearing})
    fires.sort(key=lambda fire: fire["miles"])
    # No features at all is good news; features we cannot read are not.
    return require(readable or not found, {
        "count": len(fires),
        "capped": doc.get("exceededTransferLimit") is True,
        "nearest": fires[:_KEEP]})
