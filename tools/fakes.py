"""Stand-ins for the board's display objects, and a store full of fixtures.

Shared by tools/render.py and the tests. Not copied to the board.
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from sources import (air, fires, freezing, home, mountains, passes,
                     recent_snow, river, river_forecast, river_week, roads,
                     shasta, snotel)
from store import Store

NOW = 1797988800  # Dec 22 2026, 5:20 PM Pacific
# A public river gauge, not anybody's home, and a made-up road service key.
SETTINGS = {"HOME_LAT": "42.43", "HOME_LON": "-123.32",
            "TRIPCHECK_KEY": "test-key"}
FIXTURES = (
    (home, "home"), (mountains, "mtn"), (recent_snow, "recent_snow"),
    (freezing, "freezing"), (river, "usgs"), (river_week, "week"),
    (river_forecast, "fc"), (snotel, "sno"), (shasta, "shasta"),
    (air, "aqi"), (fires, "fire"), (passes, "iss"), (roads, "roads"),
)


class Bitmap:
    """Like displayio.Bitmap: bitmap[x, y] is a palette slot."""

    def __init__(self, width, height, colors):
        self.width = width
        self.height = height
        self._colors = colors
        self._slots = bytearray(width * height)

    def _index(self, at):
        x, y = at
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise IndexError("pixel out of range")
        return y * self.width + x

    def __getitem__(self, at):
        return self._slots[self._index(at)]

    def __setitem__(self, at, slot):
        if not 0 <= slot < self._colors:
            raise ValueError("slot out of range")
        self._slots[self._index(at)] = slot


class Palette:
    """Like displayio.Palette: palette[slot] is a color, 0xRRGGBB."""

    def __init__(self, colors):
        self._colors = [0] * colors

    def __len__(self):
        return len(self._colors)

    def __getitem__(self, slot):
        return self._colors[slot]

    def __setitem__(self, slot, rgb):
        self._colors[slot] = rgb


def fixture_store(now=NOW):
    """A Store holding every fixture, as if all had just arrived.

    The forecasts for Diamond Lake were recorded at Hood Meadows, before the
    lake took its place; its snow station's readings are its own.
    """
    store = Store(dict(SETTINGS),
                  {source.NAME: source.REFRESH_S for source, _ in FIXTURES})
    for source, name in FIXTURES:
        with open(os.path.join(ROOT, "tests", "fixtures", name + ".json")) as f:
            doc = json.load(f)
        store.put(source.NAME, source.parse(doc, store.settings), now)
    # The saved readings are from ten minutes after NOW.
    for gauge in store.get("river").values():
        gauge["at"] = min(gauge["at"], NOW)
    return store


def alerting(now=NOW):
    """fixture_store() with what sets off all three alerts."""
    store = fixture_store(now)
    store.put("recent_snow", {"diamond": (12.0, 15.0)}, now)
    store.put("air", {"aqi": 152}, now)
    store.put("river_forecast", [(now + 3600, 19.2, 41000)], now)
    return store
