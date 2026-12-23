#!/usr/bin/env python3
"""Write tables.py: river medians, sky events and planets.

    tools/make_tables.py

Runs on the Mac only, with no network; the board gets tables.py.
"""

import calendar
import os
import time

import fakes  # also puts the project root on the import path
import config
import timeutil

_MONTH_DAYS = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
_MEDIANS = os.path.join(fakes.ROOT, "tests", "fixtures", "usgs_medians.rdb")
_HORIZONS = os.path.join(fakes.ROOT, "tests", "fixtures",
                         "horizons_planets.txt")

# Meteor showers: the local date of the evening the peak night starts.
# Sources, opened 2026-12-22:
#   IMO 2026 https://imo.net/files/meteor-shower/cal2026.pdf
#   IMO 2027 https://imo.net/files/meteor-shower/cal2027.pdf
#   AMS      https://www.amsmeteors.org/calendar/
# The two agree on the night, except for the 2027 Lyrids, where the IMO's
# maximum (April 23 01:40 UT) falls on the evening of the 22nd and the AMS
# names the night before; the IMO is followed.
_SHOWERS = (
    (2026, 12, 13, "GEMINIDS"),
    (2027, 1, 3, "QUADRANTIDS"),
    (2027, 4, 22, "LYRIDS"),
    (2027, 5, 5, "ETA AQUARIIDS"),
    (2027, 8, 12, "PERSEIDS"),
    (2027, 10, 21, "ORIONIDS"),
    (2027, 12, 13, "GEMINIDS"),
)
# Neither had published 2028 (imo.net/files/meteor-shower/cal2028.pdf was not
# there on 2026-12-22), so those nights are derived: a shower recurs at the same
# solar longitude, so one sidereal year after its 2027 peak. Replace them with
# the IMO's when its calendar is out.
_SIDEREAL_YEAR = 31558150  # seconds, 365.25636 days
# UT peaks from the IMO 2027 calendar. It gives the Orionids a date only
# (October 22), so theirs is taken as 09h, before dawn on the night it names.
_PEAKS_2027 = (
    ("2027-01-04T03:25", "QUADRANTIDS"),
    ("2027-04-23T01:40", "LYRIDS"),
    ("2027-05-06T09:00", "ETA AQUARIIDS"),
    ("2027-08-13T09:00", "PERSEIDS"),  # "08h to 10h"
    ("2027-10-22T09:00", "ORIONIDS"),
    ("2027-12-14T20:00", "GEMINIDS"),
)
# Eclipses of which more than a penumbra can be seen from southern Oregon, by
# local date. Candidates from NASA's catalogs, opened 2026-12-22:
#   https://eclipse.gsfc.nasa.gov/LEdecade/LEdecade2021.html
#   https://eclipse.gsfc.nasa.gov/SEdecade/SEdecade2021.html
# Checked with JPL Horizons at 42.43 N, 123.32 W.
#   2028 Jan 12 04:14 UT partial lunar: moon 29 to 40 degrees up.
#   2028 Dec 31 total lunar: from here only the partial phase, from about
#     7:08 AM until the moon sets about 7:45, before totality.
# Not seen: 2028 Jul 6 lunar (moon 47 degrees or more below the horizon); the
# solar eclipses of 2027 Feb 6, 2027 Aug 2, 2028 Jan 26 and 2028 Jul 22 (with
# the sun up, the two disks never touch). The 2027 lunar ones are penumbral.
_ECLIPSES = (
    (2028, 1, 11, "PARTIAL LUNAR ECLIPSE"),
    (2028, 12, 31, "PARTIAL LUNAR ECLIPSE"),
)

# A planet counts as up when it is this high while the sun is this low.
_PLANET_DEGREES = 10
_SUN_DEGREES = -6
_PLANETS = ("mercury", "venus", "mars", "jupiter", "saturn")
_STEP_SECONDS = 20 * 60  # between the values in the Horizons file


def night_of(epoch):
    """(year, month, day) of the evening that starts the night nearest a time;
    a night runs from local noon to the next."""
    return timeutil.local(epoch - timeutil.DAY // 2)[:3]


def derived_showers():
    """The 2028 events, from the 2027 peak times."""
    return tuple(
        night_of(timeutil.parse_iso(peak) + _SIDEREAL_YEAR) + (name,)
        for peak, name in _PEAKS_2027)


def medians(path, site):
    """{(month, day): median cfs} of one site in a USGS statistics file."""
    with open(path) as f:
        rows = [line.rstrip("\n").split("\t") for line in f
                if not line.startswith("#")]
    head = rows[0]
    at = {name: head.index(name)
          for name in ("site_no", "month_nu", "day_nu", "p50_va")}
    # The row under the names gives column widths; its site_no matches none.
    return {(int(row[at["month_nu"]]), int(row[at["day_nu"]])):
            int(round(float(row[at["p50_va"]])))
            for row in rows[1:] if row[at["site_no"]] == site}


def planet_text(samples):
    """"PM VENUS MARS\nAM JUPITER" from {body: [(epoch, elevation)]} of one
    day, the sun among the bodies. PM is after local noon."""
    dark = {epoch for epoch, elevation in samples["sun"]
            if elevation <= _SUN_DEGREES}
    lines = []
    for half, after_noon in (("PM", True), ("AM", False)):
        up = [name.upper() for name in _PLANETS
              if any(elevation >= _PLANET_DEGREES and epoch in dark
                     and (timeutil.local(epoch)[3] >= 12) == after_noon
                     for epoch, elevation in samples.get(name, ()))]
        if up:
            lines.append(" ".join([half] + up))
    return "\n".join(lines) or "NO PLANETS UP"


def planets(path):
    """{(year, month): text} from the saved Horizons elevations."""
    months = {}
    with open(path) as f:
        for line in f:
            if line.startswith("#"):
                continue
            body, start, values = line.split()
            epoch = calendar.timegm(time.strptime(start, "%Y-%m-%dT%H:%M"))
            months.setdefault(timeutil.local(epoch)[:2], {})[body] = [
                (epoch + i * _STEP_SECONDS, float(value))
                for i, value in enumerate(values.split(","))]
    return {month: planet_text(samples) for month, samples in months.items()}


def render():
    """The text of tables.py."""
    median = medians(_MEDIANS, config.GRANTS_PASS)
    flows = [median[month, day]
             for month, days in enumerate(_MONTH_DAYS, 1)
             for day in range(1, days + 1)]
    lines = ['"""Made by tools/make_tables.py. Do not edit by hand."""',
             "",
             "# Median daily flow in cfs of USGS gauge %s for each day of the"
             % config.GRANTS_PASS,
             "# year, January 1 first, February 29 included. From",
             "# tests/fixtures/usgs_medians.rdb.",
             "MEDIAN_CFS = ("]
    for start in range(0, len(flows), 10):
        lines.append("    %s," % ", ".join(
            str(flow) for flow in flows[start:start + 10]))
    lines.append(")")
    derived = derived_showers()
    lines += ["",
              "# Meteor shower peak nights and eclipses, in date order. Sources are in",
              "# tools/make_tables.py. Those marked derived are not from a published",
              "# calendar: they are a sidereal year after the IMO's 2027 peaks.",
              "SKY_EVENTS = ("]
    lines += ['    (%d, %d, %d, "%s"),' % event
              + ("  # derived" if event in derived else "")
              for event in sorted(_SHOWERS + derived + _ECLIPSES)]
    lines += [")",
              "",
              "# Planets up at mid-month, from tests/fixtures/horizons_planets.txt.",
              "PLANETS = {"]
    for month, text in sorted(planets(_HORIZONS).items()):
        lines.append('    (%d, %d): "%s",' % (month + (text.replace("\n", "\\n"),)))
    lines.append("}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    with open(os.path.join(fakes.ROOT, "tables.py"), "w") as out:
        out.write(render())
