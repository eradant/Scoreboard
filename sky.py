"""Where home is, and its sunrise and sunset."""

import timeutil

# A public river gauge in Grants Pass, for a board with no home set.
_GRANTS_PASS = (42.43, -123.32)


def home(settings):
    """(latitude, longitude) from the settings, else of Grants Pass."""
    try:
        return float(settings["HOME_LAT"]), float(settings["HOME_LON"])
    except (KeyError, ValueError):
        return _GRANTS_PASS


def sun_times(settings, epoch, days=0):
    """(rise, set) epochs at home, that many days after epoch's local date."""
    return timeutil.sun(*(timeutil.date(epoch, days) + home(settings)))
