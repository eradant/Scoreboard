"""The Rogue at Grants Pass is high, or forecast to rise fast."""

import banner
import config
import gfx
import rivers
import timeutil

NAME = "river_alert"
NEEDS = ()  # either of the two sources can set it off alone
USES = ("river", "river_forecast")
SECONDS = config.ALERT_SECONDS

tick = banner.tick


def _trouble(store, now):
    """(title, value, unit, epoch) of what is wrong, or None.

    epoch is when the forecast has it, or None for what is so already.
    """
    current = rivers.reading(store, config.GRANTS_PASS, now)
    if current["ft"] is not None and current["ft"] >= config.RIVER_ACTION_FT:
        return "HIGH WATER", "%.1f" % current["ft"], "FT", None
    ahead = []  # (epoch, ft, cfs), from now on
    if not store.expired("river_forecast", now):
        ahead = [point for point in store.get("river_forecast")
                 if point[0] >= now]
    stages = [(ft, epoch) for epoch, ft, _ in ahead
              if ft is not None and epoch - now <= config.RIVER_STAGE_SECONDS]
    if stages:
        ft, epoch = max(stages, key=lambda stage: stage[0])
        if ft >= config.RIVER_ACTION_FT:
            return "HIGH SOON", "%.1f" % ft, "FT", epoch
    flows = [(cfs, epoch) for epoch, _, cfs in ahead
             if cfs is not None and epoch - now <= config.RIVER_RISE_SECONDS]
    if current["cfs"] is not None and flows:
        cfs, epoch = max(flows, key=lambda flow: flow[0])
        if (cfs >= config.RIVER_RISE_MIN_CFS
                and cfs >= config.RIVER_RISE_FACTOR * current["cfs"]):
            return "RISE SOON", rivers.commas(cfs), "CFS", epoch
    return None


def subjects(store, now):
    return (NAME,) if _trouble(store, now) else ()


def draw(s, store, now):
    title, value, unit, at = _trouble(store, now) or ("RIVER", "--", "", None)
    when = "" if at is None else "CREST " + timeutil.day_hour(at)
    banner.draw(s, gfx.BLUE, title, "ROGUE AT GRANTS PASS", value, unit, when)
