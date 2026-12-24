"""One module per screen.

Each has NAME (the module's name), NEEDS (sources without which it is skipped),
draw(s, store, now) for the whole picture and tick(s, store, now, t) for its
motion, t seconds after draw. Optional: USES, sources it shows when it has them,
and STILL = True when tick does nothing, or nothing that matters if a download
holds it up for a few seconds. None of them touches the network.

The alert screens, which only interrupt, also have SECONDS, how long one stays,
and subjects(store, now), what there is to alert about, empty for nothing. They
may have choose(subject), told which of them this turn is for.
"""
