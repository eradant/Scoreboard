"""code.py, hardware.py and net.py, run whole with the board's modules faked.

The fakes take only the arguments the real modules take, so that a slip in a
board-only file fails here and not on the panel.
"""

import ast
import contextlib
import gc
import io
import json
import os
import runpy
import sys
import time
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)
sys.path.append(os.path.join(ROOT, "tools"))

from fakes import FIXTURES, NOW, SETTINGS, Bitmap, Palette

SECRETS = dict(SETTINGS, CIRCUITPY_WIFI_SSID="test-network",
               CIRCUITPY_WIFI_PASSWORD="test-password")
UNSET = 946684800


class Stop(BaseException):
    """Ends the endless loop."""


class Board:
    def __init__(self, seconds_to_run, presses=()):
        self.seconds = 0.0
        self.end = seconds_to_run
        self.epoch = UNSET
        self.presses = list(presses)  # (seconds, key number)
        self.refreshes = 0
        self.requests = []
        self.colors = []  # of the neopixel
        self.wifi_connects = []
        self.closed = 0
        self.status = 200

    def sleep(self, seconds):
        self.seconds += seconds
        if self.seconds > self.end:
            raise Stop

    def modules(self):
        board = self

        def module(name, **things):
            made = types.ModuleType(name)
            made.__dict__.update(things)
            return made

        names = ("MTX_R1 MTX_G1 MTX_B1 MTX_R2 MTX_G2 MTX_B2 MTX_ADDRA "
                 "MTX_ADDRB MTX_ADDRC MTX_ADDRD MTX_CLK MTX_LAT MTX_OE "
                 "NEOPIXEL BUTTON_UP BUTTON_DOWN").split()

        class Group(list):
            pass

        class TileGrid:
            def __init__(self, bitmap, *, pixel_shader):
                self.bitmap = bitmap

        def rgbmatrix(*, width, height, bit_depth, rgb_pins, addr_pins,
                      clock_pin, latch_pin, output_enable_pin, tile,
                      serpentine, doublebuffer):
            assert (width, height, bit_depth, tile) == (128, 64, 3, 2)
            assert serpentine and not doublebuffer
            return object()

        class Display:
            def __init__(self, matrix):
                self.auto_refresh = True
                self.root_group = None

            def refresh(self):
                assert not self.auto_refresh and self.root_group
                board.refreshes += 1

        class Events:
            def get(self):
                if board.presses and board.presses[0][0] <= board.seconds:
                    _, number = board.presses.pop(0)
                    return types.SimpleNamespace(key_number=number,
                                                 pressed=True)
                return None

        class Keys:
            def __init__(self, pins, *, value_when_pressed, pull):
                assert pins == ("BUTTON_UP", "BUTTON_DOWN")
                assert not value_when_pressed and pull
                self.events = Events()

        class NeoPixel:
            def __init__(self, pin, count, *, brightness, auto_write):
                pass

            def fill(self, color):
                board.colors.append(color)

        class Radio:
            enabled = True
            connected = False

            def connect(self, ssid, password, *, timeout):
                assert (ssid, password) == ("test-network", "test-password")
                board.wifi_connects.append(timeout)
                self.connected = True

        class Response:
            def __init__(self, url):
                self.status_code = board.status
                self.headers = {"date": time.strftime(
                    "%a, %d %b %Y %H:%M:%S GMT",
                    time.gmtime(NOW + int(board.seconds)))}
                self.url = url

            def json(self):
                # Several sources share an address, so compare the whole
                # request first; some carry dates, and match on the address.
                asked = {source.url(SETTINGS, NOW): name
                         for source, name in FIXTURES}
                name = asked.get(self.url) or next(
                    name for url, name in asked.items()
                    if url.split("?")[0] == self.url.split("?")[0])
                path = os.path.join(ROOT, "tests", "fixtures",
                                    name + ".json")
                with open(path) as f:
                    return json.load(f)

            def close(self):
                board.closed += 1

        class Session:
            def __init__(self, pool, ssl_context):
                pass

            def get(self, url, *, headers, timeout, allow_redirects):
                expected = {"User-Agent": "curl/8.7.1"}
                if "tripcheck" in url:  # the only request that carries a key
                    expected["Ocp-Apim-Subscription-Key"] = "test-key"
                assert headers == expected
                assert timeout == 15
                assert allow_redirects == ("tripcheck" not in url)
                board.requests.append(url)
                return Response(url)

        def close_all(socket_pool=None, *, release_references=False):
            pass

        class RTC:
            @property
            def datetime(self):
                return time.localtime(board.epoch)

            @datetime.setter
            def datetime(self, value):
                board.epoch = int(time.mktime(value)) - int(board.seconds)

        def reset():
            raise AssertionError("restarted")

        return {
            "board": module("board", **{name: name for name in names}),
            "displayio": module(
                "displayio", release_displays=lambda: None, Group=Group,
                TileGrid=TileGrid, Bitmap=Bitmap, Palette=Palette),
            "rgbmatrix": module("rgbmatrix", RGBMatrix=rgbmatrix),
            "framebufferio": module("framebufferio",
                                    FramebufferDisplay=Display),
            "keypad": module("keypad", Keys=Keys),
            "neopixel": module("neopixel", NeoPixel=NeoPixel),
            "microcontroller": module(
                "microcontroller", reset=reset,
                cpu=types.SimpleNamespace(
                    reset_reason="microcontroller.ResetReason.POWER_ON")),
            "wifi": module("wifi", radio=Radio()),
            "rtc": module("rtc", RTC=RTC),
            "adafruit_requests": module("adafruit_requests", Session=Session),
            "adafruit_connection_manager": module(
                "adafruit_connection_manager",
                get_radio_socketpool=lambda radio: "pool",
                get_radio_ssl_context=lambda radio: "context",
                connection_manager_close_all=close_all),
        }

    def run(self, secrets=SECRETS):
        """Run code.py until the time is up; returns what it printed."""
        patches = (
            mock.patch.dict(sys.modules, self.modules()),
            mock.patch.object(os, "getenv", secrets.get),
            mock.patch.object(gc, "mem_free", lambda: 1234567, create=True),
            mock.patch.object(time, "sleep", self.sleep),
            mock.patch.object(time, "time",
                              lambda: self.epoch + int(self.seconds)),
            mock.patch.object(time, "monotonic_ns",
                              lambda: int(self.seconds * 1e9)),
        )
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            for patch in patches:
                patch.start()
            try:
                for name in ("app", "hardware", "net"):
                    sys.modules.pop(name, None)
                runpy.run_path(os.path.join(ROOT, "code.py"),
                               run_name="__main__")
            except Stop:
                pass
            finally:
                for patch in reversed(patches):
                    patch.stop()
        return out.getvalue()


class BoardTests(unittest.TestCase):
    def test_code_py_runs_through_screens_and_buttons(self):
        board = Board(60, presses=((15, 0), (20, 1), (40, 1)))
        out = board.run()
        self.assertRegex(
            out, r"^status up_min=0 free=1234567 ok=12 failed=0 frame_ms=0"
                 r" shown=1 missing=\S+ reset=POWER_ON\n$")
        self.assertGreater(board.refreshes, 500)  # about 15 to 20 a second
        self.assertEqual(board.presses, [])
        # At start up, each once: home, air, passes, roads, three river and
        # five snow sources.
        self.assertEqual(len(board.requests), 12)
        self.assertEqual(board.closed, 12)
        self.assertEqual(board.epoch, NOW)
        self.assertEqual(board.wifi_connects, [5])
        self.assertIn((0, 0, 255), board.colors)

    def test_failures_print_nothing_private(self):
        board = Board(400)
        board.status = 500
        out = board.run()
        self.assertIn("status 500", out)
        self.assertEqual(board.closed, len(board.requests))
        for secret in SECRETS.values():
            self.assertNotIn(secret, out)
        self.assertNotIn("http", out)

    def test_runs_with_no_settings_at_all(self):
        board = Board(30)
        out = board.run(secrets={"CIRCUITPY_WIFI_SSID": "test-network",
                                 "CIRCUITPY_WIFI_PASSWORD": "test-password"})
        self.assertEqual([line.split()[0] for line in out.splitlines()],
                         ["status"])
        self.assertEqual(len(board.requests), 8)  # home needs coordinates

    def test_every_screen_module_is_registered(self):
        with open(os.path.join(ROOT, "code.py")) as f:
            tree = ast.parse(f.read())
        [screens] = [
            node.value for node in tree.body
            if isinstance(node, ast.Assign)
            and getattr(node.targets[0], "id", None) == "SCREENS"]
        modules = {name[:-3]
                   for name in os.listdir(os.path.join(ROOT, "screens"))
                   if name.endswith(".py") and name != "__init__.py"}
        self.assertEqual({item.id for item in screens.elts}, modules)

    def test_board_files_compile_and_are_deployed(self):
        with open(os.path.join(ROOT, "tools", "deploy.sh")) as f:
            deploy = f.read()
        for folder in (".", "screens", "sources"):
            for name in os.listdir(os.path.join(ROOT, folder)):
                if name.endswith(".py"):
                    with open(os.path.join(ROOT, folder, name)) as f:
                        compile(f.read(), name, "exec")
                    if folder == "." and name != "code.py":
                        self.assertIn("--include='/%s'" % name, deploy)


if __name__ == "__main__":
    unittest.main()
