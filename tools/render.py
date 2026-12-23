#!/usr/bin/env python3
"""Draw one screen from the fixtures into build/<screen>.png.

    tools/render.py <screen> [seconds]

With seconds, tick() is also called for that moment of the screen's motion.
The alert screens are drawn with data that sets them off.
"""

import importlib
import os
import struct
import sys
import zlib

import fakes  # also puts the project root on the import path
import gfx

SCALE = 8
_RADIUS = 0.45 * SCALE
_UNLIT = 20  # the least a channel shows, so that dark LEDs can still be seen


def _chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data)))


def png(bitmap, palette):
    """PNG bytes of the panel, each LED a round dot on black."""
    # For each of a dot's scanlines, which of its pixels are inside it.
    dot = [[(i + 0.5 - SCALE / 2) ** 2 + (j + 0.5 - SCALE / 2) ** 2
            <= _RADIUS ** 2 for i in range(SCALE)] for j in range(SCALE)]
    raw = bytearray()
    for y in range(gfx.HEIGHT):
        colors = []
        for x in range(gfx.WIDTH):
            rgb = palette[bitmap[x, y]]
            colors.append(bytes(max(_UNLIT, rgb >> n & 255)
                                for n in (16, 8, 0)))
        for inside in dot:
            raw.append(0)  # no filter
            for color in colors:
                for lit in inside:
                    raw += color if lit else b"\0\0\0"
    header = struct.pack(">IIBBBBB", gfx.WIDTH * SCALE, gfx.HEIGHT * SCALE,
                         8, 2, 0, 0, 0)  # 8-bit RGB
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", header)
            + _chunk(b"IDAT", zlib.compress(bytes(raw))) + _chunk(b"IEND", b""))


def render(name, seconds=None, store=None):
    """Draw screens.<name> and return the path of its PNG."""
    screen = importlib.import_module("screens." + name)
    surface = gfx.Surface(fakes.Bitmap(gfx.WIDTH, gfx.HEIGHT, 256),
                          fakes.Palette(256))
    if store is None:
        # Only an alert screen has subjects; the fixtures are too calm for one.
        alert = hasattr(screen, "subjects")
        store = fakes.alerting() if alert else fakes.fixture_store()
    screen.draw(surface, store, fakes.NOW)
    if seconds is not None:
        screen.tick(surface, store, fakes.NOW, seconds)
    folder = os.path.join(fakes.ROOT, "build")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name + ".png")
    with open(path, "wb") as f:
        f.write(png(surface.bitmap, surface.palette))
    return path


def main(args):
    if len(args) not in (1, 2):
        sys.exit("usage: tools/render.py <screen> [seconds]")
    print(render(args[0], float(args[1]) if len(args) == 2 else None))


if __name__ == "__main__":
    main(sys.argv[1:])
