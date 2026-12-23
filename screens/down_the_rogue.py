"""Flow at the gauges down the Rogue, drawn as a river that widens with it."""

import math

import config
import gfx
import rivers

NAME = "down_the_rogue"
NEEDS = ("river",)
STILL = True

# Upstream to downstream: name, gauge, column, labelled above the river.
_ALONG = (("DODGE", "14339000", 14, True),
          ("RAYGOLD", "14359000", 46, False),
          ("GRANTS P", config.GRANTS_PASS, 80, True),
          ("AGNESS", "14372300", 112, False))
_APPLEGATE = "14366000"
_ILLINOIS = "14377100"

_RIVER = 0x006DDB
# Rows the river may cover, which leaves a row clear of the labels.
_TOP = 25
_BOTTOM = 37


def _centre(x):
    return 31 + 3 * math.sin(x * 0.092 + 0.3)


def _half_width(cfs):
    return max(1, min(6, math.sqrt(max(cfs, 0)) / 15))


def _river(s, flows):
    widths = [(x, _half_width(flows[gauge]))
              for _, gauge, x, _ in _ALONG if flows[gauge] is not None]
    for x in range(gfx.WIDTH):
        half = rivers.curve(widths, x) if widths else 1
        top = max(_TOP, math.floor(_centre(x) - half + 0.5))
        bottom = min(_BOTTOM, math.floor(_centre(x) + half + 0.5))
        s.rect(x, top, 1, bottom - top + 1, _RIVER)
        for y in range(top, bottom + 1):
            if (x * 3 + y * 17) % 41 < 5:
                s.px(x, y, gfx.ICE)


def _gauge(s, name, cfs, x, above):
    s.disc(x, math.floor(_centre(x) + 0.5), 1, gfx.WHITE)
    s.text(name, x, 11 if above else 48, gfx.DIM, 0, 0.5)
    text = rivers.commas(cfs)
    width = s.width(text)
    left = max(0, min(gfx.WIDTH - width, math.floor(x - width / 2 + 0.5)))
    s.text(text, left, 17 if above else 39, gfx.SUN)


def _short(cfs):
    """A flow in few characters: 999, 12.3K, 100K."""
    if cfs is None or cfs < 1000:
        return rivers.commas(cfs)
    tenths = (cfs + 50) // 100  # of a thousand
    if tenths < 1000:
        return "%d.%dK" % (tenths // 10, tenths % 10)
    return "%dK" % ((cfs + 500) // 1000)


def _tributaries(s, applegate, illinois):
    for number in (rivers.commas, _short):  # short if both are in flood
        left = "APPLEGATE " + number(applegate)
        right = "ILLINOIS " + number(illinois)
        if s.width(left, 0) + s.width(right, 0) <= 120:  # 3 columns between
            break
    s.text(left, 3, 57, gfx.ICE, 0)
    s.text(right, 126, 57, gfx.ICE, 0, 1)


def draw(s, store, now):
    s.clear()
    flows = {gauge: rivers.reading(store, gauge, now)["cfs"]
             for gauge in config.GAUGES}
    s.text("THE ROGUE", 3, 2, gfx.WHITE)
    s.text("CFS", 126, 3, gfx.DIM, 0, 1)
    _river(s, flows)
    for name, gauge, x, above in _ALONG:
        _gauge(s, name, flows[gauge], x, above)
    _tributaries(s, flows[_APPLEGATE], flows[_ILLINOIS])


def tick(s, store, now, t):
    pass
