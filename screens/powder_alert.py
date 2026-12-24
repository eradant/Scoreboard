"""A mountain has had a powder day's snow in the last 24 hours: a rider carves
across and throws up spray."""

import math

import config
import gfx
import pictures
import snow

NAME = "powder_alert"
NEEDS = ("recent_snow",)
SECONDS = config.ALERT_SECONDS

_ROUNDING = 0.001  # a sum of hourly inches can fall this far short

_chosen = None  # the mountain rotation put this turn up for

_RIDER = ("......hhh......", ".....ghhhh.....", ".....ggjhh.....",
          "......jjj......", "a...jjjjjjj....", ".jjjjjjjjJjj...",
          "..jj.jjjjJ.jj..", ".....jjjJJ..jja", ".....pppPP.....",
          "...pppppPPPP...", "..ppPP....PPp..", "..pp........Pp.",
          "b.pp........PPb", "bbbbbbbbbbbbbbb")
_CLOTHES = {letter: gfx.eye(rgb) for letter, rgb in (
    ("h", 0x18C2A0), ("g", 0xFFE27A), ("j", 0xFF8A1E), ("J", 0xB8500C),
    ("a", 0x20263C), ("p", 0x2B3A78), ("P", 0x182250), ("b", 0xFF3F8F))}
_SPRAY = [gfx.eye(rgb) for rgb in (0xFFFFFF, 0xDDE9FF, 0xAFC8F2, 0x86A8E0)]
# Worked out once, to keep up with the frames: (column, row, color, is board)
# of each dot of the rider, and (start, reach, height) of each fleck of snow.
_DOTS = [(i - 7, j - 13, _CLOTHES[letter], letter == "b")
         for j, row in enumerate(_RIDER) for i, letter in enumerate(row)
         if letter != "."]
_FLECKS = [(gfx.noise(i), 12 + gfx.noise(i + 50) * 20,
            3 + gfx.noise(i + 9) * 11) for i in range(30)]

_CLEAR = 36  # no words from this row down, so no need to look for them

_dots = gfx.Dots()
_words = gfx.Words(edge=True)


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
    _dots.forget()
    _words.clear()
    pictures.show(s, "powder")
    _words.text(s, "POWDER DAY", 64, 3, pictures.icy, 2, 0.5)
    _words.text(s, config.MOUNTAINS[key]["name"], 5, 22, pictures.WHITE)
    _words.text(s, snow.inches(snow.recent_snow(store, key, now)), 123, 20,
                pictures.SUN, 2, 1)
    tick(s, store, now, 0)


def _slope(x):
    return 62 - x * 0.09 + math.sin(x * 0.06) * 2.5


def tick(s, store, now, t):
    u = t * 0.2 % 1  # how far across, from right to left
    x = 140 - u * 158
    turn = math.sin(u * 14)
    y = _slope(x) - 1 + turn * 0.8
    points = []
    for start, reach, height in _FLECKS:
        age = (start + t * 1.7) % 1
        points.append((x + 6 + age * reach,
                       y - math.sin(age * 2.6) * height + age * 3,
                       _SPRAY[int(age * 4)]))
    lean = round(turn)
    for i, j, rgb, board in _DOTS:
        if board:
            points.append((x + i, y + j + i * 0.13 * lean, rgb))
        else:
            points.append((x + i + (lean if j < -5 else 0), y + j, rgb))
    _dots.move(s, [(int(px), int(py), rgb) for px, py, rgb in points
                   if 0 <= px < gfx.WIDTH and 0 <= py < gfx.HEIGHT
                   and (py >= _CLEAR or not _words.covers(int(px), int(py)))])
