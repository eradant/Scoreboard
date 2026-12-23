# Download timings on the board

Measured 2026-12-22 on the MatrixPortal S3, CircuitPython 9.1.1, with
`tools/deploy.sh --bench` (`tools/bench/code.py`), the panel running with the
scoreboard's display settings.

Each source was fetched five times with the project's own `url()` and `parse()`.
Every fetch opened a new connection, as after minutes of idling. "Total" is the
pause: request, reading, JSON decoding and parsing. Times are medians in
seconds, except "worst". "Free" is the lowest `gc.mem_free()` seen with the
reply and its decoded form still held.

| Source | Request | Read | Decode and parse | Total | Worst | Bytes | Free |
|---|---|---|---|---|---|---|---|
| home | 2.87 | 0.02 | 0.08 | 2.96 | 3.05 | 2140 | 1966336 |
| mountains | 2.85 | 0.02 | 0.09 | 2.95 | 3.32 | 2787 | 1959488 |
| recent_snow | 2.83 | 0.02 | 0.05 | 2.90 | 3.10 | 3582 | 1961168 |
| freezing | 2.90 | 0.03 | 0.31 | 3.24 | 3.55 | 4856 | 1946720 |
| river | 1.01 | 0.04 | 0.10 | 1.14 | 1.40 | 5647 | 1942416 |
| river_week | 0.91 | 0.02 | 0.03 | 0.95 | 1.01 | 2343 | 1971312 |
| river_forecast | 1.99 | 0.03 | 0.12 | 2.15 | 2.38 | 6066 | 1944048 |
| snotel | 2.19 | 0.02 | 0.05 | 2.26 | 2.67 | 2603 | 1958144 |
| shasta | 1.22 | 0.02 | 0.03 | 1.27 | 1.67 | 1389 | 1961296 |
| air | 2.31 | 0.01 | 0.00 | 2.33 | 2.74 | 306 | 1993760 |
| fires | 1.46 | 0.01 | 0.01 | 1.48 | 1.54 | 805 | 1983216 |
| passes | 2.16 | 0.01 | 0.05 | 2.23 | 2.27 | 1525 | 1979456 |

- All 60 fetches: median **2.25 s**, worst **3.55 s** (`freezing`).
- Slowest source: `freezing`, median 3.24 s, worst 3.55 s.
- No source failed. All twelve parsed under CircuitPython.
- Free memory: 2,017,952 bytes at start, 1,942,416 at the lowest.
- Setting 8,192 bitmap pixels: 0.16 to 0.18 s before the downloads,
  0.13 to 0.15 s after.

Most of each pause is the request (connection and first reply). Reused
connections were not timed.

## Decision

The median pause is over 2 seconds, so set `config.FETCH_ONLY_ON_STILL = True`.
