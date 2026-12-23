"""The time and date, with the temperature if it is known."""

import gfx
import timeutil

NAME = "clock"
NEEDS = ()
USES = ("home",)

_WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
_MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN",
           "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
_SNOW = 0x24496D
_FLAKES = 16

_dots = gfx.Dots()
_shown = None  # (hour, minute) on the panel


def _time(s, clock):
    """The large time, whitest at the top."""
    hour, minute = clock
    s.text("%d:%02d" % (hour % 12 or 12, minute), 64, 10,
           lambda k: gfx.mix(gfx.WHITE, gfx.ICE, k), 4, 0.5)


def draw(s, store, now):
    global _shown
    s.clear()
    _dots.forget()
    _, month, day, hour, minute, weekday = timeutil.local(now)
    _shown = (hour, minute)
    _time(s, _shown)
    s.text("%s %s %d" % (_WEEKDAYS[weekday], _MONTHS[month - 1], day), 4, 52,
           gfx.DIM)
    if not store.expired("home", now):
        temp = store.get("home")["temp"]
        if temp is not None:
            s.text("%d°" % round(temp), 124, 52, gfx.SUN, 1, 1)
    tick(s, store, now, 0)


def tick(s, store, now, t):
    global _shown
    clock = timeutil.local(now)[3:5]
    if clock != _shown:
        _dots.move(s, [])
        s.rect(0, 10, gfx.WIDTH, 28, 0)
        _shown = clock
        _time(s, clock)
    _dots.move(s, gfx.flakes(t, _FLAKES, _SNOW, speed=5),
               behind=True)
