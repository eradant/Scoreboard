"""A mountain has had a powder day's snow in the last 24 hours."""

import banner
import config
import gfx
import snow

NAME = "powder_alert"
NEEDS = ("recent_snow",)
SECONDS = config.ALERT_SECONDS

_PINK = 0xFF4992
_ROUNDING = 0.001  # a sum of hourly inches can fall this far short

_chosen = None  # the mountain rotation put this turn up for

tick = banner.tick


def _ranked(store, now):
    """[(key, inches)] of the mountains with a figure, most snow first."""
    ranked = []
    for place, key in enumerate(config.MOUNTAIN_KEYS):
        inches = snow.recent_snow(store, key, now)
        if inches is not None:
            # place keeps ties in config order: the board's sort does not.
            ranked.append((-inches, place, key))
    return [(key, -less) for less, _, key in sorted(ranked)]


def subjects(store, now):
    """The mountains over the threshold, most snow first."""
    return tuple(key for key, inches in _ranked(store, now)
                 if inches >= config.POWDER_INCHES - _ROUNDING)


def choose(key):
    global _chosen
    _chosen = key


def draw(s, store, now):
    over = subjects(store, now)
    ranked = _ranked(store, now)
    # The data may have changed since the choice was made.
    if _chosen in over:
        key = _chosen
    else:
        key = ranked[0][0] if ranked else config.MOUNTAIN_KEYS[0]
    banner.draw(s, _PINK, "POWDER DAY", config.MOUNTAINS[key]["name"],
                snow.inches(snow.recent_snow(store, key, now)))
