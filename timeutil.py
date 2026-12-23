"""Dates, US Pacific time, sun and moon. Runs on CircuitPython and the Mac.

CircuitPython floats are single precision, so epochs and day counts stay
integers. Floats only ever hold angles and offsets of less than a day or so.
"""

import math

DAY = 86400
_J2000_DAYS = 10957  # 2000-01-01, counted from 1970-01-01
_PST = -8 * 3600
_PDT = -7 * 3600
_SATURDAY = 5  # Monday is 0
_AHEAD = 300  # a time this far in the future can be put down to clocks
WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
# The days in each month of a leap year, for tables with a place for every date.
MONTH_DAYS = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
_MONTHS = "JanFebMarAprMayJunJulAugSepOctNovDec"
MONTHS = tuple(_MONTHS[i:i + 3].upper() for i in range(0, 36, 3))

_J2000_NOON = 946728000  # 2000-01-01 12:00 UTC
# The moon's mean elongation and anomaly and the sun's mean anomaly: each at
# J2000 and per day, in millionths of a degree, so that they stay integers.
_ELONGATION = (297850192, 12190749)
_MOON_ANOMALY = (134963396, 13064993)
_SUN_ANOMALY = (357529109, 985600)


def _days_from_civil(year, month, day):
    """Days since 1970-01-01."""
    if month <= 2:
        year -= 1
    era = year // 400
    year_of_era = year - era * 400
    day_of_year = (153 * ((month + 9) % 12) + 2) // 5 + day - 1
    day_of_era = (year_of_era * 365 + year_of_era // 4
                  - year_of_era // 100 + day_of_year)
    return era * 146097 + day_of_era - 719468


def _civil_from_days(days):
    days += 719468
    era = days // 146097
    day_of_era = days - era * 146097
    year_of_era = (day_of_era - day_of_era // 1460 + day_of_era // 36524
                   - day_of_era // 146096) // 365
    day_of_year = day_of_era - (365 * year_of_era + year_of_era // 4
                                - year_of_era // 100)
    shifted_month = (5 * day_of_year + 2) // 153  # March is 0
    day = day_of_year - (153 * shifted_month + 2) // 5 + 1
    month = (shifted_month + 2) % 12 + 1
    year = year_of_era + era * 400 + (1 if month <= 2 else 0)
    return year, month, day


def _weekday(days):
    return (days + 3) % 7  # 1970-01-01 was a Thursday


def _epoch(year, month, day, hour=0, minute=0, second=0):
    return (_days_from_civil(year, month, day) * DAY
            + hour * 3600 + minute * 60 + second)


def parse_iso(s):
    """UTC epoch from "2026-12-23T01:20[:00[.000]][Z|+00:00]"."""
    if not isinstance(s, str):
        raise ValueError("time is not a string")
    second = 0
    rest = s[16:]
    if rest.startswith(":"):
        second = int(rest[1:3])
        rest = rest[3:]
    if rest.startswith("."):
        rest = rest[1:].lstrip("0123456789")
    offset = 0
    if rest and rest != "Z":
        # "+05:30", "+0530" or the hours alone, "+05".
        offset = (int(rest[1:3]) * 3600
                  + int(rest[3:].lstrip(":") or 0) * 60)
        if rest[0] == "-":
            offset = -offset
    return _epoch(int(s[0:4]), int(s[5:7]), int(s[8:10]),
                  int(s[11:13]), int(s[14:16]), second) - offset


def parse_http_date(s):
    """UTC epoch from an HTTP Date header, "Wed, 23 Dec 2026 01:20:07 GMT"."""
    _, day, month_name, year, clock, _ = s.split()
    hour, minute, second = clock.split(":")
    month = _MONTHS.find(month_name)
    if len(month_name) != 3 or month < 0 or month % 3:
        raise ValueError("unknown month " + month_name)
    return _epoch(int(year), month // 3 + 1, int(day),
                  int(hour), int(minute), int(second))


def _nth_sunday(year, month, n):
    first = _days_from_civil(year, month, 1)
    return first + (6 - _weekday(first)) % 7 + 7 * (n - 1)


def _pacific_offset(epoch):
    year = _civil_from_days(epoch // DAY)[0]
    # 2 AM standard time on the second Sunday of March is 10:00 UTC, and
    # 2 AM daylight time on the first Sunday of November is 09:00 UTC.
    starts = _nth_sunday(year, 3, 2) * DAY + 10 * 3600
    ends = _nth_sunday(year, 11, 1) * DAY + 9 * 3600
    return _PDT if starts <= epoch < ends else _PST


def _local_days(epoch):
    return (epoch + _pacific_offset(epoch)) // DAY


def local(epoch):
    """(year, month, day, hour, minute, weekday) in US Pacific time."""
    days, seconds = divmod(epoch + _pacific_offset(epoch), DAY)
    year, month, day = _civil_from_days(days)
    return (year, month, day, seconds // 3600, seconds % 3600 // 60,
            _weekday(days))


def age(then, now):
    """Seconds since then, or None if it lies in the future, so that nothing
    seems new for as long as a clock was wrong. A little ahead is allowed."""
    return now - then if now - then >= -_AHEAD else None


def noon(epoch):
    """That day's local noon, give or take the hour of a clock change."""
    hour, minute = local(epoch)[3:5]
    return epoch - hour * 3600 - minute * 60 + DAY // 2


def date(epoch, days=0):
    """(year, month, day) in Pacific time, that many days after epoch."""
    return local(noon(epoch) + days * DAY)[:3]


def days_to_saturday(epoch):
    """Days from today to the coming Saturday; 0 on a Saturday."""
    return (_SATURDAY - _weekday(_local_days(epoch))) % 7


def next_saturday(epoch):
    """(year, month, day) of the coming Saturday, today included."""
    return _civil_from_days(_local_days(epoch) + days_to_saturday(epoch))


def days_to(epoch, year, month, day):
    """Days from today to that date; negative once it has passed."""
    return _days_from_civil(year, month, day) - _local_days(epoch)


def clock_text(hour, minute):
    """"6:12", on a twelve hour clock."""
    return "%d:%02d" % (hour % 12 or 12, minute)


def hour_label(epoch):
    """"6P", the hour on a twelve hour clock."""
    hour = local(epoch)[3]
    return "%d%s" % (hour % 12 or 12, "A" if hour < 12 else "P")


def day_hour(epoch):
    """"SAT 4 AM", the local day and hour."""
    hour, _, weekday = local(epoch)[3:]
    return "%s %d %s" % (WEEKDAYS[weekday], hour % 12 or 12,
                         "AM" if hour < 12 else "PM")


def days_until(epoch, month, day):
    """Days from today to the next month/day; 0 when it is today.

    February 29 counts as March 1 in a year that has none.
    """
    today = _local_days(epoch)
    year = _civil_from_days(today)[0]
    target = _days_from_civil(year, month, day)
    if target < today:
        target = _days_from_civil(year + 1, month, day)
    return target - today


def sun(year, month, day, lat, lon):
    """(rise_epoch, set_epoch) for that date; east longitude is positive."""
    days = _days_from_civil(year, month, day)
    n = days - _J2000_DAYS
    lon_days = -lon / 360  # how far local noon trails Greenwich noon

    # Mean anomaly in units of 1e-8 degree, reduced while still an integer.
    anomaly = (35752910000 + 98560028 * n) % 36000000000
    m = math.radians(anomaly / 100000000 + 0.98560028 * lon_days)
    center = (1.9148 * math.sin(m) + 0.02 * math.sin(2 * m)
              + 0.0003 * math.sin(3 * m))
    ecliptic = m + math.radians(center + 282.9372)

    sin_dec = math.sin(ecliptic) * math.sin(math.radians(23.4397))
    cos_dec = math.sqrt(1 - sin_dec * sin_dec)
    phi = math.radians(lat)
    cos_hour = ((math.sin(math.radians(-0.833)) - math.sin(phi) * sin_dec)
                / (math.cos(phi) * cos_dec))
    half_day = int(math.acos(cos_hour) / (2 * math.pi) * DAY)

    transit = lon_days + 0.0053 * math.sin(m) - 0.0069 * math.sin(2 * ecliptic)
    noon = days * DAY + DAY // 2 + int(transit * DAY)
    return noon - half_day, noon + half_day


def moon(epoch):
    """(percent_lit, waxing), from the main terms of the moon's orbit."""
    seconds = epoch - _J2000_NOON

    def angle(element):
        start, rate = element
        return math.radians(
            (start + rate * seconds // DAY) % 360000000 / 1000000)

    elongation = angle(_ELONGATION)
    moon_anomaly = angle(_MOON_ANOMALY)
    sun_anomaly = angle(_SUN_ANOMALY)
    # The sun-moon angle seen from the moon, in degrees (Meeus, chapter 48).
    phase = (180 - math.degrees(elongation)
             - 6.289 * math.sin(moon_anomaly)
             + 2.1 * math.sin(sun_anomaly)
             - 1.274 * math.sin(2 * elongation - moon_anomaly)
             - 0.658 * math.sin(2 * elongation)
             - 0.214 * math.sin(2 * moon_anomaly)
             - 0.11 * math.sin(elongation))
    lit = (1 + math.cos(math.radians(phase))) * 50
    return int(lit + 0.5), (180 - phase) % 360 < 180
