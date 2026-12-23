#!/usr/bin/env python3
"""Follow the board's serial port over a long run, and sum the run up.

    tools/watch.py [--port PATH] [--log FILE]
    tools/watch.py --summary [FILE]

Every line the board prints goes to the log with the time it arrived, under
build/watch/, which git ignores. The port is opened for reading only and with
echo off: nothing is ever sent to the board. It carries on when the board
restarts or is unplugged, until stopped with Ctrl-C.

Without --port it follows only a port that the Mac lists as CircuitPython's.
--summary ends with PASS, or with FAIL and why, judged as a 24-hour run.
"""

import argparse
import collections
import datetime
import glob
import math
import os
import plistlib
import re
import select
import statistics
import subprocess
import sys
import termios
import time
import xml.parsers.expat

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(ROOT, "build", "watch")

_RETRY_SECONDS = 2
# CircuitPython sets a window title, which holds the board's network address.
_TITLE = re.compile(rb"\x1b\][^\r\n]*?(?:\x1b\\|\x07)")
# A title holds no newline, so one with a newline after it was cut off.
_CUT_TITLE = re.compile(rb"\x1b\](?=[^\n]*\n)")
_TITLE_END = re.compile(rb"^[^\x1b]*\x1b\\")  # one already under way
_ESCAPE = re.compile(rb"\x1b\[[0-9;?]*[A-Za-z]")
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_LONGEST = 65536  # bytes held for a line or a title that never ends


class Lines:
    """Turns the bytes from the port into lines of text."""

    def __init__(self):
        self._held = b""

    def feed(self, data):
        held = _CUT_TITLE.sub(b"", _TITLE.sub(b"", self._held + data))
        title = held.find(b"\x1b]")  # one that has not ended yet
        unfinished = b""
        if title >= 0:
            held, unfinished = held[:title], held[title:]
        parts = held.split(b"\n")
        rest = parts.pop()
        self._held = rest[-_LONGEST:] + unfinished[:_LONGEST]
        lines = []
        for part in parts:
            part = _ESCAPE.sub(b"", _TITLE_END.sub(b"", part))
            text = _CONTROL.sub("", part.decode("utf-8", "replace")).rstrip()
            if text:
                lines.append(text)
        return lines


def circuitpython_ports(listing):
    """The console port of each CircuitPython board in ioreg's plist."""
    devices = []

    def walk(node, device):
        if node.get("IOObjectClass") == "IOUSBHostDevice":
            device = {"circuitpython": False, "ports": []}
            devices.append(device)
        if device is not None:
            if node.get("IORegistryEntryName", "").startswith(
                    "CircuitPython CDC"):
                device["circuitpython"] = True
            if "IOCalloutDevice" in node:
                device["ports"].append(node["IOCalloutDevice"])
        for child in node.get("IORegistryEntryChildren", ()):
            walk(child, device)

    for node in plistlib.loads(listing) if listing else ():
        walk(node, None)
    # A board with a second, data, port numbers it after the console.
    return sorted(min(device["ports"]) for device in devices
                  if device["circuitpython"] and device["ports"])


def find_ports():
    try:
        listing = subprocess.run(
            ["ioreg", "-a", "-r", "-c", "IOUSBHostDevice", "-l"],
            capture_output=True, check=True).stdout
        return circuitpython_ports(listing)
    except (OSError, subprocess.CalledProcessError, ValueError,
            xml.parsers.expat.ExpatError):  # a listing that cannot be read
        return []


def open_port(path):
    """A file descriptor that can only read, set so the Mac sends nothing."""
    fd = os.open(path, os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        mode = termios.tcgetattr(fd)
        mode[0] = 0  # no XON or XOFF
        mode[1] = 0
        # Leave the lines as they are on closing.
        mode[2] = (mode[2] | termios.CLOCAL | termios.CREAD) & ~termios.HUPCL
        mode[3] = 0  # no echo, which would send the board its own output
        # Never 1200 baud: that restarts the board into its bootloader.
        mode[4] = mode[5] = termios.B115200
        mode[6][termios.VMIN] = 1
        mode[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, mode)
    except BaseException:
        os.close(fd)
        raise
    return fd


def read_port(fd, path, emit, stop=lambda: False):
    """Give emit() each line until the port goes away."""
    lines = Lines()
    while not stop():
        if not select.select([fd], [], [], 1)[0]:
            if not os.path.exists(path):
                return
            continue
        try:
            data = os.read(fd, 4096)
        except BlockingIOError:
            continue
        except OSError:
            return
        if not data:
            return
        for line in lines.feed(data):
            emit(line)


def follow(port, emit, note, find=find_ports, sleep=time.sleep):
    """Read for ever, from port or else whichever board can be identified."""
    told = None
    while True:
        path = port or next(iter(find()), None)
        fd = None
        if path:
            try:
                fd = open_port(path)
            except (OSError, termios.error):
                pass
        if fd is None:
            if path:
                waiting = "waiting for " + path
            else:
                waiting = "waiting for a CircuitPython board"
                others = glob.glob("/dev/cu.usbmodem*")
                if others:
                    waiting += ("; not following %s, which cannot be identified"
                                " (use --port)" % ", ".join(others))
            if waiting != told:
                print(waiting, file=sys.stderr)
                told = waiting
        else:
            told = None
            note("port opened " + path)
            try:
                read_port(fd, path, emit)
            finally:
                os.close(fd)
            note("port lost " + path)
        sleep(_RETRY_SECONDS)


# The summary.

_STATUS = "status "
_STOPPED = "# watcher stopped"
# What a run has to be to pass.
_RUN_HOURS = 24
_GAP_LIMIT_MINUTES = 12  # a line is due every ten
# Uptime is in whole minutes, so it may trail the Mac's clock by this much.
_UPTIME_SLACK_MINUTES = 2
# Pressing the board's reset this soon after starting the watcher begins the run.
_START_MINUTES = 10
# Memory's trend: how long a run has to be to have one, and the rate that counts.
_TREND_HOURS = 6
_STEADY_BYTES_AN_HOUR = 1024
_FLOOR_BYTES = 500000  # about 1.9 million free is normal for the panel


def _parse(lines):
    """[(time, text)] of the log's lines that have a time."""
    parsed = []
    for line in lines:
        stamp, _, text = line.rstrip("\n").partition(" ")
        try:
            parsed.append((datetime.datetime.fromisoformat(stamp), text))
        except ValueError:
            pass
    return parsed


def _status(text):
    """The values of a status line, or None if it is not one or was cut short."""
    if not text.startswith(_STATUS):
        return None
    values = dict(part.split("=", 1) for part in text.split()[1:]
                  if "=" in part)
    try:
        for name in ("up_min", "free", "ok", "failed", "frame_ms"):
            values[name] = int(values[name])
        values["missing"]
    except (KeyError, ValueError):
        return None
    return values


def _minutes(earlier, later):
    return (later - earlier).total_seconds() / 60


def _from_the_start(entries):
    """entries without the status lines from before the run began.

    A start-up line in the first ten minutes of a log begins the run: whatever
    the board was doing before then is not part of it.
    """
    earlier = None  # index of the last status line passed
    cut = 0
    for i, (when, text) in enumerate(entries):
        if _minutes(entries[0][0], when) > _START_MINUTES:
            break
        values = _status(text)
        if values:
            if "reset" in values and earlier is not None:
                cut = earlier + 1
            earlier = i
    return entries[cut:]


def _restarted(before, after):
    """True if the board started again between two status lines."""
    (then, old), (now, new) = before, after
    return ("reset" in new or new["up_min"] < old["up_min"]
            # The start-up line was missed, and too little uptime has passed.
            or new["up_min"] - old["up_min"]
            < _minutes(then, now) - _UPTIME_SLACK_MINUTES)


def _slope(points):
    """The change in y for each x, by least squares, or None."""
    if len(points) < 3:
        return None
    mean_x = sum(x for x, _ in points) / len(points)
    mean_y = sum(y for _, y in points) / len(points)
    spread = sum((x - mean_x) ** 2 for x, _ in points)
    if not spread:
        return None
    return sum((x - mean_x) * (y - mean_y) for x, y in points) / spread


def _fall(points):
    """(bytes an hour, first hour's median, last hour's, whether falling) of
    [(hours, free)], or None if they are too thin to say.

    Falling means that the medians fell and so did each half by itself: a
    single step down, however big, leaves one half level.
    """
    if not points:
        return None
    begin, end = points[0][0], points[-1][0]
    middle = (begin + end) / 2
    slopes = [_slope(points),
              _slope([p for p in points if p[0] <= middle]),
              _slope([p for p in points if p[0] > middle])]
    if None in slopes:
        return None
    first = statistics.median(y for x, y in points if x < begin + 1)
    last = statistics.median(y for x, y in points if x > end - 1)
    limit = -_STEADY_BYTES_AN_HOUR
    falling = (all(slope < limit for slope in slopes)
               and last - first < limit * (end - begin - 1))
    return slopes[0], first, last, falling


def _trend(run):
    """(bytes an hour, first hour's median, last hour's, word) of free memory,
    or None for a run too short or too thin to say.

    The first hour, while things settle, is left out. It is "falling" if the
    rest is, or if its second half is on its own: a leak can start late.
    """
    start = run[0][0]
    if _minutes(start, run[-1][0]) < _TREND_HOURS * 60:
        return None
    points = [(_minutes(start, when) / 60, values["free"])
              for when, values in run if _minutes(start, when) >= 60]
    whole = _fall(points)
    if whole is None:
        return None
    slope, first, last, falling = whole
    middle = (points[0][0] + points[-1][0]) / 2
    late = _fall([p for p in points if p[0] > middle])
    if falling or (late and late[3]):
        word = "falling"
    else:
        word = "rising" if slope > _STEADY_BYTES_AN_HOUR else "steady"
    return slope, first, last, word


def _counted(things):
    return ", ".join("%s %d" % item
                     for item in collections.Counter(things).most_common()
                     ) or "none"


def _several(count, thing):
    return "%d %s%s" % (count, thing, "" if count == 1 else "s")


def _past_limit(minutes):
    """A wait that is too long, never printed as if it were just the limit."""
    if round(minutes) > _GAP_LIMIT_MINUTES:
        return "%d" % round(minutes)
    return "%.1f" % (math.ceil(minutes * 10) / 10)


def summarize(lines, now):
    """The summary of a log's lines, as text. now is an aware datetime."""
    entries = _from_the_start(_parse(lines))
    statuses = []  # (time, values)
    failures, errors, tracebacks = [], [], 0
    for when, text in entries:
        values = _status(text)
        if values:
            statuses.append((when, values))
        elif text.startswith("fetch failed: "):
            failures.append(text.split()[2])
        elif text.startswith("wifi connect failed"):
            failures.append("wifi")
        elif text.startswith("error: "):
            errors.append(text[len("error: "):])
        elif text.startswith("Traceback "):
            tracebacks += 1
    if not statuses:
        return ("No status lines. The board prints one at start-up and one"
                " every ten minutes.\nTracebacks: %d\nFAIL:\n"
                "  no status lines" % tracebacks)

    first, last = statuses[0][0], statuses[-1][0]
    hours = _minutes(first, last) / 60
    gap = max((_minutes(a[0], b[0])
               for a, b in zip(statuses, statuses[1:])), default=0)
    restarts = []
    run_from = 0  # index of the first line since the last restart
    for i in range(1, len(statuses)):
        if _restarted(statuses[i - 1], statuses[i]):
            run_from = i
            when, values = statuses[i]
            restarts.append("  %s, uptime %d min after %d, reset %s" % (
                when.strftime("%b %d %H:%M"), values["up_min"],
                statuses[i - 1][1]["up_min"],
                values.get("reset", "not seen")))

    free = [values["free"] for _, values in statuses]
    trend = _trend(statuses[run_from:])
    missing = statuses[-1][1]["missing"]
    # A run ended on purpose is judged as it stood then, not as of now.
    stopped = entries[-1][1] == _STOPPED
    quiet = _minutes(last, entries[-1][0] if stopped else now)

    reasons = []
    if hours < _RUN_HOURS:
        reasons.append("%.1f hours covered, %d needed"
                       % (math.floor(hours * 10) / 10, _RUN_HOURS))
    if quiet > _GAP_LIMIT_MINUTES:
        reasons.append("no status line for the last %s min"
                       % _past_limit(quiet))
    if gap > _GAP_LIMIT_MINUTES:
        reasons.append("a gap of %s min between status lines (limit %d)"
                       % (_past_limit(gap), _GAP_LIMIT_MINUTES))
    if restarts:
        reasons.append(_several(len(restarts), "restart"))
    if tracebacks:
        reasons.append(_several(tracebacks, "traceback"))
    if errors:
        reasons.append(_several(len(errors), "screen error"))
    if trend is None:
        reasons.append("too few lines to tell the memory trend")
    elif trend[3] == "falling":
        reasons.append("free memory is steadily falling")
    if min(free) < _FLOOR_BYTES:
        reasons.append("free memory fell to %d bytes (floor %d)"
                       % (min(free), _FLOOR_BYTES))
    if missing != "none":
        reasons.append("screens not shown: " + missing)

    return "\n".join([
        "Hours covered: %.1f (%s to %s)" % (
            hours, first.strftime("%b %d %H:%M"),
            last.strftime("%b %d %H:%M")),
        "  %d status lines, longest gap %d min, last was %d min ago" % (
            len(statuses), round(gap), round(_minutes(last, now))),
        "Restarts seen: %d" % len(restarts),
    ] + restarts + [
        "Free memory: first %d, last %d, lowest %d" % (
            free[0], free[-1], min(free)),
        "  trend: " + ("too few lines" if trend is None else
                       "%+.1f KB an hour, first hour median %d, last hour"
                       " median %d (%s)" % ((trend[0] / 1024,) + trend[1:])),
        "Downloads: %d ok, %d failed" % (
            sum(values["ok"] for _, values in statuses),
            sum(values["failed"] for _, values in statuses)),
        "Failures by source: " + _counted(failures),
        "Screen errors: " + _counted(errors),
        "Tracebacks: %d" % tracebacks,
        "Longest frame: %d ms" % max(values["frame_ms"]
                                     for _, values in statuses),
        "Screens not yet shown: " + missing,
    ] + (["FAIL:"] + ["  " + reason for reason in reasons]
         if reasons else ["PASS"]))


def _now():
    return datetime.datetime.now().astimezone()


def main(args):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--port", help="the serial port, such as"
                        " /dev/cu.usbmodem1101")
    parser.add_argument("--log", help="the file to add to")
    parser.add_argument("--summary", nargs="?", const="", metavar="FILE",
                        help="sum up a log; the newest if none is named")
    options = parser.parse_args(args)

    if options.summary is not None:
        path = options.summary
        if not path:
            logs = sorted(glob.glob(os.path.join(LOG_DIR, "*.log")))
            if not logs:
                sys.exit("no log in " + LOG_DIR)
            path = logs[-1]
        with open(path, errors="replace") as f:
            print(path)
            print(summarize(f, _now()))
        return

    path = options.log
    if not path:
        os.makedirs(LOG_DIR, exist_ok=True)
        path = os.path.join(LOG_DIR,
                            _now().strftime("watch-%Y%m%d-%H%M%S.log"))
    print("writing to " + path)
    with open(path, "a", buffering=1) as log:  # a line at a time

        def emit(line):
            entry = "%s %s" % (_now().isoformat(timespec="seconds"), line)
            log.write(entry + "\n")
            print(entry)

        try:
            follow(options.port, emit, lambda text: emit("# " + text))
        except KeyboardInterrupt:
            emit(_STOPPED)


if __name__ == "__main__":
    main(sys.argv[1:])
