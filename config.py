"""Places, screen order, seasons and thresholds. Runs on the board and the Mac.

CircuitPython dicts do not keep their order, so anything ordered is a tuple.
"""

# Mountains, in the order the forecast requests list them.
MOUNTAIN_KEYS = ("ashland", "shasta", "bachelor", "diamond")
# The ones with lifts, which compete for Saturday.
RIDE_KEYS = ("ashland", "shasta", "bachelor")
# "elevation" is the forecast height in meters; "snotel" is the snow station.
MOUNTAINS = {
    "ashland": {"name": "MT ASHLAND", "short": "ASHLAND",
                "lat": 42.08, "lon": -122.72, "elevation": 2010,
                "base_ft": 6344, "top_ft": 7533, "drive_h": 1,
                "snotel": "341:OR:SNTL"},
    "shasta": {"name": "MT SHASTA", "short": "SHASTA",
               "lat": 41.32, "lon": -122.20, "elevation": 2100,
               "base_ft": 5500, "top_ft": 7536, "drive_h": 1.75,
               "snotel": None},  # Sand Flat, from CDEC instead
    "bachelor": {"name": "MT BACHELOR", "short": "BACHELOR",
                 "lat": 43.99, "lon": -121.68, "elevation": 2300,
                 "base_ft": 5700, "top_ft": 9065, "drive_h": 3.5,
                 "snotel": "815:OR:SNTL"},
    # Snowmobiles and splitboards: no lifts, so no drive to weigh. From the
    # lake to the top of Mt Thielsen.
    "diamond": {"name": "DIAMOND LAKE", "short": "DIAMOND",
                "lat": 43.18, "lon": -122.14, "elevation": 1610,
                "base_ft": 5190, "top_ft": 9184,
                "snotel": "442:OR:SNTL"},
}

# USGS Rogue River gauges.
GAUGES = ("14339000", "14359000", "14361500",
          "14372300", "14366000", "14377100")
GRANTS_PASS = "14361500"
# Readings above these are faults: no river here comes near them.
MAX_CFS = 2000000
MAX_STAGE_FT = 200

FIRE_RADIUS_MILES = 75

# How bright the panel is, from 0.25 to 1. Half the light looks about three
# quarters as bright.
BRIGHTNESS = 0.4

# Screens, by module name.
SCREEN_SECONDS = 10
EVERY_LOOP = ("right_now", "snow_report", "mountains", "river_now", "clock")
TAKE_TURNS = ("five_day", "diamond_lake", "next_24", "best_time", "ride_saturday",
              "freezing_level", "river_outlook", "smoke", "sun_moon",
              "night_sky", "sky_event", "down_the_rogue", "snowpack", "road",
              "wildfire")
TURNS_PER_LOOP = 3

# Seasons. Screens in neither list run all year.
SNOW_MONTHS = (11, 12, 1, 2, 3, 4)
SNOW_SCREENS = ("snow_report", "diamond_lake", "mountains", "ride_saturday", "freezing_level",
                "snowpack", "road")
FIRE_MONTHS = (6, 7, 8, 9, 10)
FIRE_SCREENS = ("wildfire",)
FIRE_EVERY_LOOP = ("smoke",)  # in fire months, shown every loop
# Screens that only interrupt, in the order they take turns.
ALERT_SCREENS = ("smoke_alert", "river_alert", "powder_alert")
SNOW_ALERTS = ("powder_alert",)  # the snow months only
# Outside the snow months these take over the snow screens' every-loop places.
OFF_SEASON_SWAP = {"snow_report": "river_outlook", "mountains": "best_time"}

# Store: when data gets the amber dot, and when it is too old to show.
STALE_REFRESHES = 3
STALE_SECONDS = 9 * 3600  # at the latest, for what is seldom refreshed
EXPIRE_SECONDS = 12 * 3600

# Alerts.
ALERT_SECONDS = 20
ALERT_EVERY_SECONDS = 5 * 60
POWDER_INCHES = 10  # or more in 24 hours, at any mountain
SMOKE_AQI = 100  # above this
RIVER_RISE_FACTOR = 2  # forecast at least this many times the current flow
RIVER_RISE_SECONDS = 48 * 3600
RIVER_RISE_MIN_CFS = 3000  # a doubling to less than this is not worth telling
RIVER_ACTION_FT = 18  # or forecast to reach this stage at Grants Pass
# How far ahead the stage counts. The alert names the crest by weekday, so this
# has to stay under a week.
RIVER_STAGE_SECONDS = 6 * 86400

# Downloads pause the panel (median 2.25 s on the board), so they wait for a
# still screen; see FETCH_OVERDUE_SECONDS.
FETCH_ONLY_ON_STILL = True

# Fetching. A source with a STILL screen in front of it is fetched when due;
# otherwise it waits for a screen change once this far overdue.
FETCH_OVERDUE_SECONDS = 120
# Waits before a source that failed is tried again: after its first failure in
# a row, its second and so on. The last one repeats.
RETRY_SECONDS = (60, 120, 300, 900, 3600)
# It is taken for an outage once this many sources, from this many services,
# have failed with no success between; so one broken service never is. Then
# there is one try of any source each so often, and the network is rebuilt now
# and then. The LOADING screen ends as soon as there are that many services.
OUTAGE_SOURCES = 3
OUTAGE_SERVICES = 2
OUTAGE_RETRY_SECONDS = 300
RECONNECT_SECONDS = 900
RECOVERY_SECONDS = 900  # the longest wait left to a source after an outage
URGENT_SECONDS = 3600  # Aurora is interrupted from this long before data expires
FETCH_TIMEOUT = 15
# A restart needs failures for this long, with Wi-Fi up and no success, and no
# unexpired data. So it comes at most once in this time.
RESTART_SECONDS = 3600
WIFI_TIMEOUT = 5  # for one attempt to join
WIFI_RETRY_SECONDS = 120
TIME_KNOWN_EPOCH = 1767225600  # a clock before 2026 has not been set
STATUS_SECONDS = 600  # between the status lines on the serial port

# Main loop.
# The only screen there is gets redrawn this often, though nothing else changes.
REDRAW_SECONDS = 15 * 60
FRAME_SECONDS = 0.06  # about 16 frames a second
# A screen's motion time starts over after this long, while it is still exact
# in the board's single precision. Aurora comes round a whole number of times.
MOTION_WRAP_MS = 1200000
RESTART_AFTER = 10  # errors in a row outside the screens before restarting
# A screen that fails this many turns running is left out for a while.
SCREEN_STRIKES = 3
SCREEN_ASIDE_SECONDS = 3600
