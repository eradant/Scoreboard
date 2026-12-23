"""Latest reading from each source, and how old it is."""

import config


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

    def _older_than(self, name, now, seconds):
        return now - self._readings[name][1] > seconds

    def stale(self, name, now):
        """Has data, but has missed three refreshes."""
        limit = config.STALE_REFRESHES * self._refresh[name]
        return name in self._readings and self._older_than(name, now, limit)

    def expired(self, name, now):
        """Has nothing fit to show."""
        return (name not in self._readings
                or self._older_than(name, now, config.EXPIRE_SECONDS))
