# LED panel redesign

Status: approved 2026-12-22. Items marked **(my call)** were proposed in the draft and approved with it.

## What and why

The panel moves off sports scores and becomes a glanceable display for weather, snow, the Rogue River, air quality and the night sky, plus one visualizer. Success: a glance answers "is it worth going out, up the mountain, or down to the river?"

**Goals**
- All 21 screens from the mockups, looking like the mockups.
- Live data fetched by the board itself, with nothing else to run or host.
- Runs unattended for weeks.

**Not goals:** sports, sound-reactive visualizers, a phone app, new hardware.

**It has failed if** it shows stale numbers as though they were current, crashes to a blank panel, or freezes often enough to notice.

## Hardware

Adafruit MatrixPortal S3, CircuitPython 9.1.1, 128 x 64 LEDs (four 64 x 32 tiles), 3-bit color drawn through a 5-bit display so that it can be dimmed, two buttons. The existing display setup in `code.py` stays as it is.

## Approaches

| Approach | Trade-off |
|---|---|
| GitHub helper builds one file | Fewest downloads, but data can lag, runs outside the panel and posts a file publicly |
| **Board fetches everything (chosen)** | Nothing else to run and nothing posted; each source is handled on the board |

Measured after the choice: every source answers in under 7 KB when asked narrowly, about 30 KB for a full sweep. The old sports feed was about 250 KB per refresh. Space station passes also work.

## Screens and rotation

Ten seconds per screen. Nineteen screens rotate; Powder alert only interrupts, and Aurora sits behind a button.

- **Every loop (my call):** Right now, Snow report, Mountain comparison, River right now, Clock.
- **Three more per loop, taking turns (my call):** Five-day forecast, Next 24 hours, Best time to go out, Where to ride Saturday, Rain or snow line, River outlook, Smoke and air, Sun and moon, Night sky, Next sky event, Down the Rogue, Season snowpack, Road to the mountain, Wildfire watch.
- A loop is about 80 seconds, and everything in season appears within about 7 minutes.
- Snow report shows a different mountain each time. Five-day forecast does the same.

**Seasons (my call)**
- November to April: snow, ride, freezing level, snowpack and road screens.
- June to October: Wildfire watch, and Smoke and air moves to every loop.
- All year: the rest. Out of season, Snow report and Mountain comparison give up their every-loop places to River outlook and Best time to go out.

**Buttons**
- UP: next screen. During an alert, dismisses it for the day.
- DOWN: Aurora on or off. Alerts do not interrupt Aurora **(my call)**.

**Interruptions:** shown for 20 seconds, at most every 5 minutes **(my call)**
- Powder: 10 inches or more in 24 hours at any of the four mountains.
- Smoke: air quality index above 100.
- River: forecast to at least double within 48 hours, or to reach 18 ft at Grants Pass, the Weather Service's action level.

## Data

All free. "No key" means nothing to sign up for.

| Screens | Source | Refresh | Reply size |
|---|---|---|---|
| Right now, Next 24 hours, Best time | Open-Meteo, Grants Pass area, no key | 15 min | 2 KB |
| Snow report, comparison, five-day, ride | Open-Meteo for each mountain's elevation, no key | 60 min | 3 KB |
| Rain or snow line | Open-Meteo freezing level, no key | 60 min | 3 KB |
| River right now, Down the Rogue | USGS current readings, six gauges, no key | 15 min | 6 KB |
| River right now (past week) | USGS daily values, no key | 6 hours | 2 KB |
| River outlook | National Weather Service forecast, no key | 60 min | 6 KB |
| Snowpack, snow depth | SNOTEL: Big Red (Ashland), Three Creeks (Bachelor), Diamond Lake; no key | 6 hours | 3 KB |
| Shasta snow depth | California CDEC, Sand Flat, no key | 6 hours | 1 KB |
| Smoke and air | Open-Meteo air quality, no key | 30 min | <1 KB |
| Wildfire watch | Federal incident feed, within 75 miles, no key | 30 min, summer | 1 KB+ |
| Night sky (station passes) | g7vrd satellite passes, no key; labels itself alpha | 6 hours | 2 KB |
| Road to the mountain | Oregon TripCheck, two stations: Siskiyou Summit southbound (the way to Shasta) and the Mt Ashland ski road; **needs a free key** | 15 min, winter | 2 KB |
| Sun, moon, sky events, planets, river normals | Calculated, or tables stored on the board | none | 0 |

**Rules**
- "Last 24h" is the sum of the last 24 hourly snowfall values, not a calendar day.
- River "percent of normal" compares with the USGS median for the date, stored on the board as a table.
- Snowpack shows three mountains. Sand Flat gives Shasta a depth but no "normal" to compare with.
- Station passes count only when the sky is dark enough: within two and a half hours after sunset or before sunrise.
- Sky events and planets are tables covering 2027 and 2028.
- **Ride score (my call):** inches of snow in the 48 hours before Saturday, minus 2 points per hour of driving, minus 5 if the freezing level is above the base. Drive hours: Ashland 1, Shasta 1.75, Bachelor 3.5, Meadows 5.
- **Best time score (my call):** each daylight hour starts at 100 and loses points outside 45 to 75°F, for wind over 10 mph, for rain, and for air quality above 50.

## When things go wrong

- One failed source never affects the others. Its screens keep the last good numbers.
- Once data is three refreshes old, or 9 hours if that comes first, the screen shows a small amber dot. After 12 hours the screen drops out of rotation. No data at all means it is skipped.
- Data that seems to come from more than five minutes in the future, after the clock was wrong, counts as expired.
- Without Wi-Fi: Clock, Sun and moon, Next sky event and Aurora keep running once the time has been set. Until then, only Aurora runs.
- The clock is set from the replies. Once it is set, a time more than five minutes off is believed only if the next reply agrees.
- Road to the mountain stays out of rotation without a key. It covers only Siskiyou Summit and the Mt Ashland road, and says OLD REPORT once a report has run out or is 12 hours old.
- **One broken source** is tried again after 1, 2, 5 and 15 minutes, then every 60. If the service says it is asked too often, the wait is at least that source's refresh time.
- **An outage** is three sources failing in a row, from at least two services, with no success between. Then any one source is tried every 5 minutes, and the network is reset at most every 15. After the first success everything due is fetched within 20 minutes.
- **LOADING** ends as soon as two services in a row have failed. Aurora then shows until the time is known.
- **A restart** needs an hour of failures with Wi-Fi up and no success, and no data under 12 hours old. So it comes at most once an hour.

## Keeping it smooth

The board pauses animation while it downloads. So it fetches one source at a time, only as a screen changes, and never during Aurora except to get the time or to replace data that is close to 12 hours old or past it. A pause measured 2.25 seconds on the board (median), so downloads wait for a still screen, but no more than two minutes.

Aurora moves by shifting its colors rather than redrawing 8,192 pixels, which is how it can run smoothly on this board.

## Code layout

- `code.py`: startup and the main loop only.
- `config.py`: rotation, seasons, thresholds, mountains and gauges.
- `gfx.py`: one shared drawing surface, the two pixel fonts and shapes.
- `sources/`: one small file per data source. Each turns a reply into plain numbers.
- `screens/`: one small file per screen. Each draws from those numbers and never touches the network.
- `rotation.py`: what shows next, seasons, buttons and alerts.

Wi-Fi details, the TripCheck key and the home forecast location live in `settings.toml`, which `.gitignore` keeps out of git. The repository is public. A `settings.example.toml` with blank values shows what is needed. The old Adafruit IO username and key are not used and are left out.

Team logos and sports code are removed from the board. They stay in git history.

## Testing

- Sources, scoring, seasons and alerts run on the Mac against saved replies, including broken and empty ones.
- Every screen is rendered on the Mac and compared with its mockup.
- On the board: download timings, free memory, and a 24-hour run without a restart before calling it done.

## Build order

1. Time the downloads on the board, and set up drawing.
2. Clock, Right now, Aurora, buttons and rotation. Usable from here on.
3. Snow screens and Powder alert.
4. River screens and alert.
5. Air, fire, sky and road screens.
6. 24-hour run.

## Left to the builder

Exact pixel nudges, animation speeds, internal names, and how replies are parsed.
