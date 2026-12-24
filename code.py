"""LED panel: weather, snow, river, air and sky on a MatrixPortal S3.

This only puts the parts together; app.py holds the main loop. Wi-Fi details,
keys and the home location come from settings.toml and are never printed.
"""

import os

import app
import config
import gfx
import hardware
import net
import rotation
import store
from screens import (aurora, best_time, clock, diamond_lake, down_the_rogue,
                     five_day, freezing_level, mountains, next_24, night_sky,
                     powder_alert, ride_saturday, right_now, river_alert,
                     river_now, river_outlook, road, sky_event, smoke,
                     smoke_alert, snow_report, snowpack, sun_moon, wildfire)
from sources import (air, fires, freezing, home, passes, recent_snow, river,
                     river_forecast, river_week, roads, shasta, snotel)
from sources import mountains as mountain_days  # a screen has the same name

# To add a screen, import it and name it here. Its NEEDS decide what to fetch.
SCREENS = (clock, right_now, river_now, river_outlook, down_the_rogue,
           snow_report, diamond_lake, mountains, five_day, next_24, ride_saturday,
           freezing_level, snowpack, best_time, smoke, wildfire, sun_moon,
           night_sky, sky_event, road, smoke_alert, river_alert, powder_alert,
           aurora)
SOURCES = (home, mountain_days, recent_snow, freezing, river, river_week,
           river_forecast, snotel, shasta, air, fires, passes, roads)

settings = {}
for key in ("HOME_LAT", "HOME_LON", "TRIPCHECK_KEY"):
    value = os.getenv(key)
    if value not in (None, ""):
        settings[key] = str(value)

device = hardware.Device()
app.App(
    gfx.Surface(device.bitmap, device.palette),
    store.Store(settings, {s.NAME: s.REFRESH_S for s in SOURCES}),
    rotation.Rotation(config, SCREENS),
    SOURCES,
    river_week,  # small, and needs no settings: for the time, failing others
    device,
    net,
).run()
