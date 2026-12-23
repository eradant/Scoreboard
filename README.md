# LED panel

Weather, snow, the Rogue River, air quality and the night sky on a 128 x 64
LED panel. The board is an Adafruit MatrixPortal S3 running CircuitPython 9.1.1.
It downloads everything itself; there is no server to run.

## What it shows

Each screen stays for ten seconds. Every loop has Right now, Snow report,
Mountain comparison, River right now and Clock, then three of the others in
turn.

| Screen | What is on it | When |
|---|---|---|
| Clock | Time, date and temperature | All year |
| Right now | Temperature, sky, today's high and low, wind | All year |
| Next 24 hours | Temperature curve and hourly snow | All year |
| Best time to go out | The best two daylight hours, today or tomorrow | All year |
| River right now | Flow, height, water temperature, percent of normal | All year |
| River outlook | Where the river forecast says the flow is going | All year |
| Down the Rogue | Flow at six gauges along the river and its tributaries | All year |
| Smoke and air | Air quality index | All year; every loop June to October |
| Sun and moon | Sunrise, sunset, day length, moon phase | All year |
| Night sky | Next space station pass and the planets that are up | All year |
| Next sky event | Days to the next meteor shower or eclipse | All year |
| Snow report | One mountain at a time: new snow, five days ahead, depth | November to April |
| Mountain comparison | New snow and five-day totals for four mountains | November to April |
| Five-day forecast | One mountain at a time: highs, lows, snow | All year |
| Where to ride Saturday | The four mountains ranked, drive time counted | November to April |
| Rain or snow line | Freezing level against each mountain | November to April |
| Season snowpack | Water in the snow compared with normal | November to April |
| Wildfire watch | Fires within 75 miles, and the two nearest | June to October |
| Road to the mountain | One road at a time: pavement, chain rule, temperature | November to April, with a key |
| Aurora | A light show, behind the DOWN button | All year |

Outside November to April, River outlook and Best time to go out take the
every-loop places of Snow report and Mountain comparison.

A small amber dot in the bottom right corner means the data has missed three
refreshes. After 12 hours it is too old to show, and the screen drops out until
new data arrives. Without Wi-Fi the screens that only need the time keep going.

Road to the mountain takes turns between Siskiyou Summit (I-5 southbound, the
way to Mt Shasta) and the Mt Ashland ski road. The reports are Oregon's, so
**there is nothing about California roads beyond the summit**; check those
before driving on to Shasta. A report that has run out, or is over 12 hours
old, shows as OLD REPORT with its time.

## Buttons

- **UP:** next screen. During an alert, it silences that alert until midnight.
- **DOWN:** Aurora on or off. Alerts do not interrupt Aurora.

## Alerts

An alert takes the panel for 20 seconds, at most once every five minutes each.

| Alert | When |
|---|---|
| Smoke | Air quality index above 100 |
| River | The river is at 18 ft or more, is forecast to reach that within six days, or is forecast to at least double within 48 hours (to 3,000 cfs or more) |
| Powder day | 10 inches or more in 24 hours at any of the four mountains, November to April |

## What comes from where

All of it is free, and only the road reports need a key.

| What | Source | Refreshed |
|---|---|---|
| Weather around home | Open-Meteo | 15 minutes |
| Mountain forecasts, new snow, freezing level | Open-Meteo | 1 hour |
| River readings | USGS | 15 minutes |
| The river's past week | USGS | 6 hours |
| River forecast | National Weather Service | 1 hour |
| Snow depth and water content | SNOTEL stations | 6 hours |
| Mt Shasta snow depth | California CDEC | 6 hours |
| Air quality | Open-Meteo | 30 minutes |
| Fires (June to October) | Federal wildfire incident feed | 30 minutes |
| Road reports (November to April) | Oregon TripCheck, with a key | 15 minutes |
| Space station passes | g7vrd satellite pass service | 6 hours |
| Sun, moon, sky events, planets, river normals | Worked out, or stored in `tables.py` | - |

### The sky tables run out at the end of 2028

After that, Next sky event drops out of rotation and Night sky stops listing
planets. The 2028 meteor showers are **derived**: no calendar was published when
the table was made, so each is one sidereal year after its 2027 peak.

To extend or correct the tables:

1. In `tools/make_tables.py`, add showers to `_SHOWERS` and eclipses to
   `_ECLIPSES`. The sources used are noted there. Once a published calendar
   covers 2028, list its dates in `_SHOWERS` and stop `render()` adding
   `derived_showers()`.
2. For planets, add elevations from JPL Horizons to
   `tests/fixtures/horizons_planets.txt`, in the form its header describes.
3. Run `tools/make_tables.py`, which rewrites `tables.py`.
4. Update the expected dates in `tests/test_sky.py`, then run the tests.

## Setting up

The panel reads `settings.toml` from the `CIRCUITPY` drive. Start from
`settings.example.toml`. If the board has no `settings.toml` yet:

    cp -n settings.example.toml /Volumes/CIRCUITPY/settings.toml

Then edit the copy on the drive:

- `CIRCUITPY_WIFI_SSID` and `CIRCUITPY_WIFI_PASSWORD`: your network.
- `HOME_LAT` and `HOME_LON`: the forecast location. Two decimals is plenty.
  Without them Right now, Next 24 hours, Best time to go out, Smoke and air
  and Wildfire watch are left out, Night sky has no station passes, and sunrise
  and sunset are worked out for a public river gauge instead.
- `TRIPCHECK_KEY`: the key for Road to the mountain. It is free: sign up for
  the TripCheck API on the Oregon Department of Transportation's developer
  portal, subscribe to its data, and copy your subscription key here. Without
  it the screen is left out, and the status line counts `road` as missing from
  November to April.

**Never commit `settings.toml`.** It holds the Wi-Fi password, your key and
your location, and this repository is public. git ignores it, and deploying
never touches it.

## Deploying

With the board plugged in by USB:

    tools/deploy.sh --dry-run   # show what would be copied
    tools/deploy.sh

It copies the board's files to `/Volumes/CIRCUITPY` (set `CIRCUITPY` if the
drive is elsewhere), then compares each one and names any that differ. The board
restarts by itself. `tools/deploy.sh --bench` installs a download timing test in
place of the panel; deploy again to put the panel back.

## Changing things

Most of it is in `config.py`. Deploy after editing.

**Thresholds:** `POWDER_INCHES`, `SMOKE_AQI`, `RIVER_ACTION_FT`,
`RIVER_STAGE_SECONDS`, `RIVER_RISE_FACTOR`, `RIVER_RISE_SECONDS`,
`RIVER_RISE_MIN_CFS`, `FIRE_RADIUS_MILES`, and how long and how often alerts
show, `ALERT_SECONDS` and `ALERT_EVERY_SECONDS`.

**Seasons and order:** `SNOW_MONTHS`, `FIRE_MONTHS`, the lists of screens in
each season, `EVERY_LOOP`, `TAKE_TURNS`, `TURNS_PER_LOOP` and `SCREEN_SECONDS`.

**Mountains:** `MOUNTAINS` holds each one's names, location, forecast elevation,
base and top, drive time and SNOTEL station; `MOUNTAIN_KEYS` sets the order.
The screens are laid out for exactly four. A change of drive time or elevation
needs nothing else. Swapping in a different mountain also means changing:

- its skyline, `_SKYLINES` in `screens/snow_report.py`
- its four-letter label, `_LABELS` in `screens/freezing_level.py`
- the three snowpack stations, `_STATIONS` in `screens/snowpack.py`
- `sources/shasta.py`, which is read for a mountain whose `snotel` is `None`
- the tests and saved replies that name the old mountains

## Adding a screen

1. Make `screens/<name>.py` with `NAME` (the same as the file), `NEEDS` (the
   sources it cannot do without), `draw(s, store, now)` and
   `tick(s, store, now, t)`. `screens/__init__.py` describes these and the
   common extras.
2. In `code.py`, import it and add it to `SCREENS`.
3. In `config.py`, add its name to `EVERY_LOOP` or `TAKE_TURNS`, and to a season
   list if it is seasonal.
4. New data needs a module in `sources/` (see `sources/__init__.py`), added to
   `SOURCES` in `code.py`.

`tools/deploy.sh` picks up new files in `screens/` and `sources/`. A new file at
the top level has to be named in the script.

## Tests

On a Mac, with nothing to install:

    python3 -m unittest discover -s tests -v

## Seeing a screen without the panel

    tools/render.py right_now
    tools/render.py night_sky 4    # four seconds into its motion

The picture goes to `build/<screen>.png`, drawn from the saved replies in
`tests/fixtures`.

## Watching a long run

The board prints a status line on its USB serial port at start-up and every ten
minutes:

    status up_min=20 free=1874432 ok=9 failed=0 frame_ms=2310 shown=15 missing=smoke,sun_moon

| Part | Meaning |
|---|---|
| `up_min` | Minutes since the panel started |
| `free` | Free memory in bytes, after collecting garbage |
| `ok`, `failed` | Downloads since the last line |
| `frame_ms` | The longest single frame since the last line, downloads included |
| `shown` | Different screens shown since start-up |
| `missing` | In-season screens not shown yet |
| `reset` | In the first line only: why the board started |

To record a run, leave the board plugged into the Mac and run:

    caffeinate -i tools/watch.py

Start it, then press the board's reset button, so that the log has the first
line with the reason for the start.
`caffeinate -i` stops the Mac from sleeping. The log goes to `build/watch/`.
The watcher sends nothing to the board, carries on if it restarts or is
unplugged, and stops with Ctrl-C. Close any other serial monitor first. It finds
the board by itself; `--port /dev/cu.usbmodemXXXX` picks one by hand, and
`--log FILE` adds to an earlier log.

To sum up the newest log, during the run or after it:

    tools/watch.py --summary

A 24-hour run passes with no restarts, free memory not steadily falling and no
screens missing. Leave Aurora off, and do not deploy while it runs.
