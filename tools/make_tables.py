#!/usr/bin/env python3
"""Write tables.py from the saved downloads it is calculated from.

    tools/make_tables.py

Runs on the Mac only; the board gets tables.py.
"""

import os

import fakes  # also puts the project root on the import path
import config

_MONTH_DAYS = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
_MEDIANS = os.path.join(fakes.ROOT, "tests", "fixtures", "usgs_medians.rdb")


def medians(path, site):
    """{(month, day): median cfs} of one site in a USGS statistics file."""
    with open(path) as f:
        rows = [line.rstrip("\n").split("\t") for line in f
                if not line.startswith("#")]
    head = rows[0]
    at = {name: head.index(name)
          for name in ("site_no", "month_nu", "day_nu", "p50_va")}
    # The row under the names gives column widths; its site_no matches none.
    return {(int(row[at["month_nu"]]), int(row[at["day_nu"]])):
            int(round(float(row[at["p50_va"]])))
            for row in rows[1:] if row[at["site_no"]] == site}


def render():
    """The text of tables.py."""
    median = medians(_MEDIANS, config.GRANTS_PASS)
    flows = [median[month, day]
             for month, days in enumerate(_MONTH_DAYS, 1)
             for day in range(1, days + 1)]
    lines = ['"""Made by tools/make_tables.py. Do not edit by hand."""',
             "",
             "# Median daily flow in cfs of USGS gauge %s for each day of the"
             % config.GRANTS_PASS,
             "# year, January 1 first, February 29 included. From",
             "# tests/fixtures/usgs_medians.rdb.",
             "MEDIAN_CFS = ("]
    for start in range(0, len(flows), 10):
        lines.append("    %s," % ", ".join(
            str(flow) for flow in flows[start:start + 10]))
    lines.append(")")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    with open(os.path.join(fakes.ROOT, "tables.py"), "w") as out:
        out.write(render())
