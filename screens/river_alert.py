"""The Rogue at Grants Pass is high, or forecast to rise fast."""

import banner
import config
import gfx
import rivers

NAME = "river_alert"
NEEDS = ()  # either of the two sources can set it off alone
USES = ("river", "river_forecast")
SECONDS = config.ALERT_SECONDS

tick = banner.tick


def _trouble(store, now):
    """(title, value, unit) of what is wrong, or None."""
    current = rivers.reading(store, config.GRANTS_PASS, now)
    ahead = []  # (seconds from now, ft, cfs)
    if not store.expired("river_forecast", now):
        ahead = [(epoch - now, ft, cfs)
                 for epoch, ft, cfs in store.get("river_forecast")
                 if epoch >= now]
    stages = [ft for _, ft, _ in ahead]
    if current["ft"] is not None:
        stages.append(current["ft"])
    if stages and max(stages) >= config.RIVER_ACTION_FT:
        return "HIGH WATER", "%.1f" % max(stages), "FT"
    flows = [cfs for wait, _, cfs in ahead
             if wait <= config.RIVER_RISE_SECONDS]
    if (current["cfs"] is not None and flows
            and max(flows) >= config.RIVER_RISE_MIN_CFS
            and max(flows) >= config.RIVER_RISE_FACTOR * current["cfs"]):
        return "RIVER RISE", rivers.commas(max(flows)), "CFS"
    return None


def subjects(store, now):
    return (NAME,) if _trouble(store, now) else ()


def draw(s, store, now):
    title, value, unit = _trouble(store, now) or ("RIVER RISE", "--", "")
    banner.draw(s, gfx.BLUE, title, "ROGUE AT GRANTS PASS", value, unit)
