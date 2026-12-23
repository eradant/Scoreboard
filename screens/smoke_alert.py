"""The air at home is unhealthy."""

import banner
import config
import gfx
from screens import smoke

NAME = "smoke_alert"
NEEDS = ("air",)
SECONDS = config.ALERT_SECONDS

tick = banner.tick


def subjects(store, now):
    if store.expired("air", now) or store.get("air")["aqi"] <= config.SMOKE_AQI:
        return ()
    return (NAME,)


def draw(s, store, now):
    aqi = store.get("air")["aqi"]
    banner.draw(s, gfx.HOT, "SMOKE", smoke.category(aqi)[0], str(aqi), "AQI")
