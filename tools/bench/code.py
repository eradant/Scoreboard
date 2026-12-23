"""Time real downloads on the board. Install with tools/deploy.sh --bench.

Fetches every source several times, using the project's own url() and parse(),
with the panel running as it does in normal use. Each fetch opens a new
connection, as it would after minutes of idling. Every line printed starts with
BENCH. Wi-Fi details come from settings.toml and are never printed.
"""

import gc
import json
import os
import time

import board
import displayio
import framebufferio
import rgbmatrix
import supervisor
import wifi

import adafruit_connection_manager
import adafruit_requests

import timeutil
from sources import (air, fires, freezing, home, mountains, passes,
                     recent_snow, river, river_forecast, river_week, shasta,
                     snotel)

# A file written from the computer must not restart a run half way through.
supervisor.runtime.autoreload = False

SOURCES = (home, mountains, recent_snow, freezing, river, river_week,
           river_forecast, snotel, shasta, air, fires, passes)
ROUNDS = 5
# A public river gauge, not anyone's home.
SETTINGS = {"HOME_LAT": "42.43", "HOME_LON": "-123.32"}
HEADERS = {"User-Agent": "curl/8.7.1"}

# The panel, set up exactly as the scoreboard does it.
displayio.release_displays()
matrix = rgbmatrix.RGBMatrix(
    width=128, height=64, bit_depth=3,
    rgb_pins=[
        board.MTX_R1, board.MTX_G1, board.MTX_B1,
        board.MTX_R2, board.MTX_G2, board.MTX_B2,
    ],
    addr_pins=[
        board.MTX_ADDRA, board.MTX_ADDRB, board.MTX_ADDRC, board.MTX_ADDRD,
    ],
    clock_pin=board.MTX_CLK,
    latch_pin=board.MTX_LAT,
    output_enable_pin=board.MTX_OE,
    tile=2, serpentine=True,
    doublebuffer=False,
)
display = framebufferio.FramebufferDisplay(matrix)

bitmap = displayio.Bitmap(128, 64, 8)
palette = displayio.Palette(8)
for i, color in enumerate((0x000000, 0x000040, 0x004000, 0x004040,
                           0x400000, 0x400040, 0x404000, 0x404040)):
    palette[i] = color
scene = displayio.Group()
scene.append(displayio.TileGrid(bitmap, pixel_shader=palette))
display.root_group = scene


def seconds_since(start):
    return (time.monotonic_ns() - start) / 1e9


def pixel_test():
    for color in (1, 2, 3):
        start = time.monotonic_ns()
        for y in range(64):
            for x in range(128):
                bitmap[x, y] = color
        print("BENCH pixels 8192 seconds %.3f" % seconds_since(start))


def connect():
    for _ in range(10):
        if wifi.radio.connected:
            return
        try:
            wifi.radio.connect(os.getenv("CIRCUITPY_WIFI_SSID"),
                               os.getenv("CIRCUITPY_WIFI_PASSWORD"))
        except Exception as error:  # the message is left out on purpose
            print("BENCH wifi failed", type(error).__name__)
            time.sleep(3)


time.sleep(3)  # time for the computer to start listening
gc.collect()
print("BENCH start free", gc.mem_free())
pixel_test()
connect()
print("BENCH wifi", "connected" if wifi.radio.connected else "not connected")

pool = adafruit_connection_manager.get_radio_socketpool(wifi.radio)
ssl_context = adafruit_connection_manager.get_radio_ssl_context(wifi.radio)
requests = adafruit_requests.Session(pool, ssl_context)

now = 0
low = gc.mem_free()


def fetch(source, attempt):
    """One download from a new connection, timed in three parts."""
    global now, low
    adafruit_connection_manager.connection_manager_close_all(pool)
    gc.collect()
    response = body = doc = data = None
    stage = "url"
    start = time.monotonic_ns()
    try:
        url = source.url(SETTINGS, now)
        stage = "request"
        start = time.monotonic_ns()
        response = requests.get(url, headers=HEADERS, timeout=30)
        got_headers = seconds_since(start)
        for key, value in response.headers.items():
            if key.lower() == "date":
                now = timeutil.parse_http_date(value)
        if response.status_code != 200:
            stage = "status %d" % response.status_code
            raise RuntimeError("not 200")
        stage = "read"
        body = response.content
        got_body = seconds_since(start)
        stage = "json"
        doc = json.loads(body)
        stage = "parse"
        data = source.parse(doc, SETTINGS)
        total = seconds_since(start)
        free = gc.mem_free()
        low = min(low, free)
        print("BENCH ok %s %d request %.2f read %.2f decode %.2f total %.2f "
              "bytes %d free %d"
              % (source.NAME, attempt, got_headers, got_body - got_headers,
                 total - got_body, total, len(body), free))
    except Exception as error:
        low = min(low, gc.mem_free())
        print("BENCH FAIL %s %d at %s after %.2f %s: %s free %d"
              % (source.NAME, attempt, stage, seconds_since(start),
                 type(error).__name__, error, gc.mem_free()))
    finally:
        if response is not None:
            try:
                response.close()
            except Exception as error:
                print("BENCH close failed", source.NAME, type(error).__name__)


# One reply first, only to set the clock from its Date header.
fetch(home, 0)
print("BENCH now", now)
for attempt in range(1, ROUNDS + 1):
    for source in SOURCES:
        fetch(source, attempt)

gc.collect()
print("BENCH end free", gc.mem_free(), "low", low)
pixel_test()
while True:
    print("BENCH DONE low", low)
    time.sleep(5)
