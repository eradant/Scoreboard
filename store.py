"""Latest reading from each source, and how old it is."""

import config


class Store:
    def __init__(self, settings, refresh):
        """refresh maps source name to its refresh time in seconds."""
        self.settings = settings
        self._refresh = refresh
        self._readings = {}  # name -> (data, epoch it arrived)
        self._failures = {}  # name -> epoch of the last try, if it failed

    def put(self, name, data, now):
        self._readings[name] = (data, now)
        self._failures.pop(name, None)

    def tried(self, name, now):
        """Note a download that failed."""
        self._failures[name] = now

    def get(self, name):
        """The latest data, or None if there has been none."""
        reading = self._readings.get(name)
        return None if reading is None else reading[0]

    def age(self, name, now):
        """Seconds since the data arrived, or None if there has been none."""
        reading = self._readings.get(name)
        return None if reading is None else now - reading[1]

    def since_failure(self, name, now):
        """Seconds since a try that failed, or None if the last one did not."""
        failed = self._failures.get(name)
        return None if failed is None else now - failed

    def _older_than(self, name, now, seconds):
        return self.age(name, now) > seconds

    def stale(self, name, now):
        """Has data, but has missed three refreshes."""
        limit = config.STALE_REFRESHES * self._refresh[name]
        return name in self._readings and self._older_than(name, now, limit)

    def expired(self, name, now):
        """Has nothing fit to show."""
        return (name not in self._readings
                or self._older_than(name, now, config.EXPIRE_SECONDS))
