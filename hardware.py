"""The MatrixPortal S3: the panel, the two buttons and the status light."""

import gc
import time

import board
import displayio
import framebufferio
import keypad
import microcontroller
import neopixel
import rgbmatrix

import config
import gfx

_LIGHTS = {"off": (0, 0, 0), "fetch": (0, 0, 255), "error": (255, 0, 0)}
_KEYS = ("up", "down")


class Device:
    """What app.App asks of the board. bitmap and palette are for gfx."""

    def __init__(self):
        displayio.release_displays()
        matrix = rgbmatrix.RGBMatrix(
            width=128, height=64, bit_depth=5,
            rgb_pins=[
                board.MTX_R1, board.MTX_G1, board.MTX_B1,
                board.MTX_R2, board.MTX_G2, board.MTX_B2,
            ],
            addr_pins=[
                board.MTX_ADDRA, board.MTX_ADDRB, board.MTX_ADDRC,
                board.MTX_ADDRD,
            ],
            clock_pin=board.MTX_CLK,
            latch_pin=board.MTX_LAT,
            output_enable_pin=board.MTX_OE,
            tile=2, serpentine=True,
            doublebuffer=False,
        )
        self._display = framebufferio.FramebufferDisplay(matrix)
        # Only finished pictures are shown, by show().
        self._display.auto_refresh = False
        self.bitmap = displayio.Bitmap(gfx.WIDTH, gfx.HEIGHT, 256)
        palette = displayio.Palette(256)
        self.palette = gfx.Dimmed(palette, config.BRIGHTNESS)
        group = displayio.Group()
        group.append(displayio.TileGrid(self.bitmap,
                                        pixel_shader=palette))
        self._display.root_group = group
        # The queue keeps presses made while a download freezes the board.
        self._keys = keypad.Keys((board.BUTTON_UP, board.BUTTON_DOWN),
                                 value_when_pressed=False, pull=True)
        self._pixel = neopixel.NeoPixel(board.NEOPIXEL, 1, brightness=0.1,
                                        auto_write=True)

    def button(self):
        """"up" or "down" for the next press not yet seen, or None."""
        event = self._keys.events.get()
        while event is not None:
            if event.pressed:
                return _KEYS[event.key_number]
            event = self._keys.events.get()
        return None

    def show(self):
        self._display.refresh()

    def light(self, state):
        self._pixel.fill(_LIGHTS[state])

    def ms(self):
        return time.monotonic_ns() // 1000000

    def sleep(self, seconds):
        time.sleep(seconds)

    def epoch(self):
        return int(time.time())

    def free_memory(self):
        """Bytes free once the garbage has been collected."""
        gc.collect()
        return gc.mem_free()

    def reset_reason(self):
        """Why the board last started, such as "POWER_ON" or "SOFTWARE"."""
        # Printed whole it reads "microcontroller.ResetReason.POWER_ON".
        return str(microcontroller.cpu.reset_reason).split(".")[-1]

    def restart(self):
        time.sleep(5)
        microcontroller.reset()
