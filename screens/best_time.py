"""The best two daylight hours to be out, today or tomorrow."""

import gfx
import scoring
import sky
import timeutil

NAME = "best_time"
NEEDS = ("home",)
USES = ("air",)
STILL = True

_POOR = 40  # a day with no hour scoring this much is not worth praising
# (lowest score, bar color) for the hours outside the best two.
_BARS = ((70, 0x929200), (40, 0x924900), (0, 0x6D2424))
_BASE = 55  # the row under the bars


def _pick(store, now):
    """(tomorrow, best_window's answer, aqi) from what is left of today, or
    from tomorrow once fewer than two daylight hours are left. The answer is
    None if the forecast has neither. The air quality is today's reading, so
    aqi is None for tomorrow."""
    hours = store.get("home")["hours"]
    # Hours still to start, and the current one if half of it is left.
    left = [row for row in hours if row[0] + 3600 - now >= 1800]
    for ahead in (0, 1):
        aqi = None
        if not ahead and not store.expired("air", now):
            aqi = store.get("air")["aqi"]
        rise, sets = sky.sun_times(store.settings, now, ahead)
        best = scoring.best_window(left, aqi, rise, sets)
        if best:
            break
    return ahead == 1, best, aqi


def _range(start, end):
    """"1-3 PM", or "11A-1P" across noon."""
    if (start < 12) == (end < 12):
        return "%d-%d %s" % (start % 12 or 12, end % 12 or 12,
                             "AM" if start < 12 else "PM")
    return "%d%s-%d%s" % (start % 12 or 12, "A" if start < 12 else "P",
                          end % 12 or 12, "A" if end < 12 else "P")


def _bars(s, scores, chosen):
    pitch = 120 // len(scores)
    left = (gfx.WIDTH - pitch * len(scores) + 2) // 2
    for i, (epoch, score) in enumerate(scores):
        height = int(3 + score * 0.14 + 0.5)
        if timeutil.local(epoch)[3] in chosen:
            color = gfx.GREEN
        else:
            color = next(rgb for low, rgb in _BARS if score >= low)
        s.rect(left + i * pitch, _BASE - height, pitch - 2, height, color)
    # The first and last hours are named, and noon if it is clear of both.
    middle = left + pitch // 2
    s.text(timeutil.hour_label(scores[0][0]), left, 58, gfx.DIM, 0)
    last = len(scores) - 1
    s.text(timeutil.hour_label(scores[last][0]),
           left + pitch * last + pitch - 2, 58, gfx.DIM, 0, 1)
    for i, (epoch, _) in enumerate(scores):
        x = middle + i * pitch
        if timeutil.local(epoch)[3] == 12 and 20 < x < 108:
            s.text("12P", x, 58, gfx.DIM, 0, 0.5)


def draw(s, store, now):
    s.clear()
    tomorrow, best, aqi = _pick(store, now)
    if best is None:
        s.text("BEST TIME", 3, 3, gfx.DIM)
        s.text("NO FORECAST", 64, 28, gfx.WHITE, 1, 0.5)
        return
    start, end, scores = best
    day = "TOMORROW" if tomorrow else "TODAY"
    poor = max(score for _, score in scores) < _POOR
    s.text(day if poor else "BEST " + day, 3, 3, gfx.DIM)
    if poor:
        s.text("POOR", 3, 14, gfx.HOT, 2)
    else:
        s.text(_range(start, end), 3, 14, gfx.GREEN, 2)

    # Temperature and wind are the average of the two hours named.
    chosen = (start, start + 1)
    picked = [epoch for epoch, _ in scores
              if timeutil.local(epoch)[3] in chosen]
    rows = [row for row in store.get("home")["hours"] if row[0] in picked]
    s.text("%d°" % round(sum(row[1] for row in rows) / len(rows)), 126, 3,
           gfx.SUN, 1, 1)
    s.text("%d MPH" % round(sum(row[4] for row in rows) / len(rows)), 126, 14,
           gfx.ICE, 1, 1)
    if aqi is not None:
        s.text("AQI %d" % aqi, 126, 25, gfx.WHITE, 1, 1)
    _bars(s, scores, () if poor else chosen)


def tick(s, store, now, t):
    pass
