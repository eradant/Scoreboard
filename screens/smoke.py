"""The air quality index, with a face and a scale."""

import config
import gfx

NAME = "smoke"
NEEDS = ("air",)
STILL = True

# (highest index, words, color) of each of the six official categories.
_CATEGORIES = (
    (50, "GOOD", gfx.GREEN),
    (config.SMOKE_AQI, "MODERATE", 0xFFDB00),
    (150, "UNHEALTHY FOR SOME", 0xFF6D00),
    (200, "UNHEALTHY", 0xFF2424),
    (300, "VERY UNHEALTHY", 0x9224B6),
    # The official maroon is too dim to read, so the words are a brighter one.
    (500, "HAZARDOUS", 0xB60049),
)
_MAROON = 0x6D0024


def _index(aqi):
    for i, (top, _, _) in enumerate(_CATEGORIES):
        if aqi <= top:
            return i
    return len(_CATEGORIES) - 1


def category(aqi):
    """(words, color) for an air quality index."""
    return _CATEGORIES[_index(aqi)][1:]


def _face(s, color, mood):
    """mood: 1 smiles, 0 is flat, -1 frowns."""
    s.disc(100, 25, 15, color)
    s.disc(94, 21, 2, 0)
    s.disc(106, 21, 2, 0)
    for x in range(-7, 8):
        curve = int(x * x / 14 + 0.5)
        y = 30 - mood * (curve - 2)
        s.rect(100 + x, y, 1, 2, 0)


def draw(s, store, now):
    s.clear()
    aqi = store.get("air")["aqi"]
    step = _index(aqi)
    words, color = category(aqi)
    s.text("AIR QUALITY", 3, 2, gfx.DIM)
    s.text(aqi, 3, 13, color, 4)
    s.text(words, 3, 46, color)
    _face(s, color, 1 if step == 0 else 0 if step == 1 else -1)

    for i, (_, _, rgb) in enumerate(_CATEGORIES):
        if i == len(_CATEGORIES) - 1:
            rgb = _MAROON
        s.rect(int(3 + i * 20.4), 59, 19, 3, rgb)
    # The marker is as far along its block as the index is in its category.
    bottom = _CATEGORIES[step - 1][0] if step else 0
    along = min(1, max(0, (aqi - bottom) / (_CATEGORIES[step][0] - bottom)))
    s.rect(int(3 + step * 20.4) + int(along * 17), 56, 2, 2, gfx.WHITE)


def tick(s, store, now, t):
    pass
