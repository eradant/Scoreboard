"""Latest reading from each source, and how old it is."""

import config
import timeutil


class Store:
    def __init__(self, settings, refresh):
        """refresh maps source name to its refresh time in seconds."""
        self.settings = settings
        self._refresh = refresh
        self._readings = {}  # name -> (data, epoch it arrived)

    def put(self, name, data, now):
        self._readings[name] = (data, now)

    def get(self, name):
        """The latest data, or None if there has been none."""
        reading = self._readings.get(name)
        return None if reading is None else reading[0]

    def age(self, name, now):
        """Seconds since the data arrived. None if there has been none, or if
        the clock was wrong and it seems to come from the future."""
        reading = self._readings.get(name)
        return None if reading is None else timeutil.age(reading[1], now)

    def stale(self, name, now):
        """Has data, but has missed three refreshes or is nine hours old."""
        age = self.age(name, now)
        return age is not None and age > min(
            config.STALE_REFRESHES * self._refresh[name], config.STALE_SECONDS)

    def expired(self, name, now):
        """Has nothing fit to show."""
        age = self.age(name, now)
        return age is None or age > config.EXPIRE_SECONDS
