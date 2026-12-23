"""tools/watch.py, on made-up logs, USB listings and a pseudo-terminal."""

import contextlib
import datetime
import io
import os
import plistlib
import random
import select
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)
sys.path.append(os.path.join(ROOT, "tools"))
sys.path.append(os.path.join(ROOT, "tests"))

import watch

START = datetime.datetime(2026, 12, 22, 14, 0,
                          tzinfo=datetime.timezone.utc)


def stamped(minutes, text):
    when = START + datetime.timedelta(minutes=minutes)
    return "%s %s" % (when.isoformat(), text)


def status(minutes, up=None, free=1800000, ok=5, failed=0, frame=2300,
           missing="none", reset=None):
    line = ("status up_min=%d free=%d ok=%d failed=%d frame_ms=%d shown=17"
            " missing=%s" % (minutes if up is None else up, free, ok, failed,
                             frame, missing))
    if reset:
        line += " reset=" + reset
    return stamped(minutes, line)


def a_day():
    """A quiet 24 hours, followed from the start."""
    return ([status(0, ok=11, frame=0, missing="clock,smoke",
                    reset="POWER_ON")]
            + [status(m) for m in range(10, 1441, 10)])


def summary(lines, minutes_after=1441):
    return watch.summarize(
        lines, START + datetime.timedelta(minutes=minutes_after))


def verdict(text):
    """"PASS", or the reasons under "FAIL:", from the end of a summary."""
    lines = text.split("\n")
    if lines[-1] == "PASS":
        return "PASS"
    return "\n".join(lines[lines.index("FAIL:") + 1:])


def run_of(free, step=10):
    """Status lines every step minutes; free(minutes) is the free memory."""
    return ([status(0, free=free(0), reset="POWER_ON")]
            + [status(m, free=free(m))
               for m in range(step, 1441, step)])


class SummaryTests(unittest.TestCase):
    def test_a_quiet_day(self):
        text = summary(a_day())
        self.assertIn("Hours covered: 24.0", text)
        self.assertIn("145 status lines, longest gap 10 min", text)
        self.assertIn("last was 1 min ago", text)
        self.assertIn("Restarts seen: 0\n", text)
        self.assertIn("first 1800000, last 1800000, lowest 1800000", text)
        self.assertIn("+0.0 KB an hour, first hour median 1800000,"
                      " last hour median 1800000 (steady)", text)
        self.assertIn("Downloads: 731 ok, 0 failed", text)
        self.assertIn("Failures by source: none", text)
        self.assertIn("Screen errors: none", text)
        self.assertIn("Tracebacks: 0", text)
        self.assertIn("Longest frame: 2300 ms", text)
        self.assertIn("Screens not yet shown: none", text)
        self.assertEqual(verdict(text), "PASS")

    def test_missing_screens_are_those_of_the_last_line(self):
        lines = [status(0, reset="POWER_ON", missing="clock,smoke"),
                 status(10, missing="smoke")]
        self.assertIn("Screens not yet shown: smoke\n", summary(lines))

    def test_a_restart_shows_as_uptime_going_back(self):
        lines = [status(0, reset="POWER_ON"), status(10), status(20),
                 status(22, up=0, reset="SOFTWARE"), status(32, up=10)]
        text = summary(lines)
        self.assertIn("Restarts seen: 1", text)
        self.assertIn("reset SOFTWARE", text)

    def test_a_restart_whose_first_line_was_missed(self):
        # Unplugged from the Mac for three hours: more uptime than before,
        # but far less than three hours more.
        lines = [status(0, reset="POWER_ON"), status(10),
                 status(190, up=60), status(200, up=70)]
        text = summary(lines)
        self.assertIn("Restarts seen: 1", text)
        self.assertIn("longest gap 180 min", text)

    def test_a_gap_without_a_restart_is_not_one(self):
        lines = [status(0, reset="POWER_ON"), status(10), status(190)]
        self.assertIn("Restarts seen: 0\n", summary(lines))

    def test_the_start_up_line_is_no_restart_when_following_began_late(self):
        lines = [status(0, up=300), status(10, up=310)]
        self.assertIn("Restarts seen: 0\n", summary(lines))

    def test_a_restart_soon_after_a_start_up_line(self):
        # Restarted three minutes in, and that start-up line was missed.
        lines = [status(0, reset="POWER_ON"), status(13, up=10)]
        self.assertIn("Restarts seen: 1", summary(lines))

    def test_uptime_rounded_down_is_no_restart(self):
        lines = [status(0, reset="POWER_ON"), status(11, up=10)]
        self.assertIn("Restarts seen: 0\n", summary(lines))

    def test_reset_pressed_once_the_watcher_is_running(self):
        lines = ([stamped(0, "# port opened /dev/cu.usbmodem1"),
                  status(2, up=300, missing="clock"),
                  stamped(3, "fetch failed: river OSError"),
                  status(4, up=0, reset="RESET_PIN")]
                 + [status(m + 4, up=m) for m in range(10, 1441, 10)])
        text = summary(lines, 1446)
        self.assertIn("Restarts seen: 0\n", text)
        self.assertIn("Hours covered: 24.0 (Dec 22 14:04", text)
        self.assertIn("145 status lines", text)
        self.assertEqual(verdict(text), "PASS")

    def test_a_start_up_line_after_ten_minutes_is_a_restart(self):
        lines = [status(0, up=300), status(10, up=310),
                 status(15, up=0, reset="RESET_PIN")]
        self.assertIn("Restarts seen: 1", summary(lines))

    def test_falling_memory(self):
        lines = [status(0, free=1900000, reset="POWER_ON")]
        lines += [status(m, free=1800000 - m * 100) for m in range(10, 601, 10)]
        text = summary(lines)
        self.assertIn("first 1900000, last 1740000, lowest 1740000", text)
        # 6,000 bytes an hour; the first hour is left out of the trend.
        self.assertIn("-5.9 KB an hour", text)
        self.assertIn("(falling)", text)

    def test_the_trend_is_of_the_run_since_the_last_restart(self):
        lines = [status(0, free=900000), status(10, free=800000),
                 status(20, up=0, reset="SOFTWARE")]
        lines += [status(m, up=m - 20) for m in range(30, 450, 10)]
        self.assertIn("(steady)", summary(lines))

    def test_too_few_lines_for_a_trend_below_six_hours(self):
        self.assertIn("trend: too few lines", summary([status(0)]))
        lines = [status(m, free=1900000 - m * 1000) for m in range(0, 360, 10)]
        self.assertIn("trend: too few lines", summary(lines))

    def test_one_step_is_not_a_leak(self):
        for at in (70, 130, 400, 720, 730, 1100, 1390):
            for size in (20000, 200000):
                lines = run_of(lambda m: 1800000 - (size if m >= at else 0))
                self.assertIn("(steady)", summary(lines), (at, size))
        lines = run_of(lambda m: 1800000 - (20000 if m >= 200 else 0))[:43]
        self.assertIn("(steady)", summary(lines))

    def test_a_steady_leak_with_noise_is_falling(self):
        lines = run_of(lambda m: 1800000 - m * 30 + (m % 7) * 500)
        text = summary(lines)
        self.assertIn("(falling)", text)
        self.assertIn("first hour median", text)
        self.assertIn("free memory is steadily falling", verdict(text))

    def test_a_leak_that_starts_late_is_falling(self):
        for hour in (6, 12, 16):
            for an_hour in (5000, 150000):
                lines = run_of(lambda m: 1940000
                               - max(0, m - hour * 60) * an_hour // 60)
                text = summary(lines)
                self.assertIn("(falling)", text, (hour, an_hour))
                self.assertIn("free memory is steadily falling",
                              verdict(text), (hour, an_hour))

    def test_two_steps(self):
        def two(first, second):
            return summary(run_of(lambda m: 1800000 - 20000 * (m >= first)
                                  - 20000 * (m >= second)))

        # Spread over the run they are a staircase, and read as falling.
        self.assertIn("(falling)", two(360, 1080))
        # Close together they are as one step.
        for first in (200, 840, 1200):
            self.assertIn("(steady)", two(first, first + 60), first)

    def test_level_memory_with_noise_is_steady(self):
        noise = random.Random(1)
        lines = run_of(lambda m: int(noise.gauss(1900000, 20000)))
        self.assertIn("(steady)", summary(lines))

    def test_memory_below_the_floor_fails(self):
        lines = run_of(lambda m: 499999 if m == 700 else 1940000)
        self.assertEqual(verdict(summary(lines)),
                         "  free memory fell to 499999 bytes (floor 500000)")
        lines = run_of(lambda m: 500000 if m == 700 else 1940000)
        self.assertEqual(verdict(summary(lines)), "PASS")

    def test_the_first_hour_is_left_out_of_the_trend(self):
        lines = run_of(lambda m: 1800000 if m >= 60 else 1900000 - m * 1000)
        self.assertIn("+0.0 KB an hour", summary(lines))

    def test_failures_errors_and_tracebacks(self):
        lines = a_day() + [
            stamped(3, "fetch failed: river status 500"),
            stamped(4, "fetch failed: air OSError"),
            stamped(5, "fetch failed: river OSError"),
            stamped(6, "wifi connect failed: ConnectionError"),
            stamped(7, "error: KeyError on smoke"),
            stamped(8, "Traceback (most recent call last):"),
            status(1450, failed=3)]
        text = summary(lines)
        self.assertIn("Failures by source: river 2, air 1, wifi 1", text)
        self.assertIn("Screen errors: KeyError on smoke 1", text)
        self.assertIn("Tracebacks: 1", text)
        self.assertIn("3 failed", text)

    def test_no_status_lines(self):
        text = summary([stamped(0, "# port opened /dev/cu.usbmodem1"), "",
                        "half a li"])
        self.assertIn("No status lines", text)
        self.assertIn("no status lines", verdict(text))

    def test_a_short_run_fails(self):
        lines = a_day()[:20]
        self.assertIn("3.1 hours covered, 24 needed",
                      verdict(summary(lines, 191)))

    def test_a_board_that_has_gone_quiet_fails(self):
        text = summary(a_day(), 1453)
        self.assertIn("no status line for the last 13 min",
                      verdict(text))
        self.assertEqual(verdict(summary(a_day(), 1452)), "PASS")

    def test_a_run_stopped_on_purpose_can_be_summed_up_later(self):
        lines = a_day() + [stamped(1445, "# watcher stopped")]
        self.assertEqual(verdict(summary(lines, 9000)), "PASS")

    def test_a_board_that_died_before_the_watcher_was_stopped(self):
        lines = a_day() + [stamped(1500, "# watcher stopped")]
        self.assertIn("no status line for the last 60 min",
                      verdict(summary(lines, 1501)))

    def test_a_gap_over_twelve_minutes_fails(self):
        lines = a_day()
        del lines[50]
        self.assertIn("a gap of 20 min between status lines (limit 12)",
                      verdict(summary(lines)))

    def test_a_gap_just_over_the_limit_does_not_read_as_the_limit(self):
        lines = a_day()
        lines[-1] = stamped(1442.2, status(1440, up=1442).split(" ", 1)[1])
        text = summary(lines, 1454.4)
        self.assertIn("a gap of 12.2 min between status lines (limit 12)",
                      verdict(text))
        self.assertIn("no status line for the last 12.2 min", verdict(text))

    def test_every_other_fault_is_named(self):
        lines = a_day()[:-1] + [
            stamped(7, "error: KeyError on smoke"),
            stamped(8, "Traceback (most recent call last):"),
            status(1440, up=5, missing="smoke")]
        reasons = verdict(summary(lines))
        self.assertIn("1 restart", reasons)
        self.assertIn("1 traceback", reasons)
        self.assertIn("1 screen error", reasons)
        self.assertIn("screens not shown: smoke", reasons)

    def test_failed_downloads_alone_do_not_fail_a_run(self):
        lines = a_day() + [stamped(5, "fetch failed: river OSError")]
        self.assertEqual(verdict(summary(lines)), "PASS")

    def test_reads_what_the_app_prints(self):
        from test_app import Rig
        rig = Rig()
        out = rig.start() + rig.run(1300)
        lines = [stamped(0, line) for line in out.splitlines()]
        text = summary(lines)
        self.assertIn("3 status lines", text)
        self.assertIn("Screens not yet shown: none", text)


class LinesTests(unittest.TestCase):
    TITLE = b"\x1b]0;\xf0\x9f\x90\x8dWi-Fi: 10.0.0.9 | code.py | 9.1.1\x1b\\"

    def test_the_title_is_left_out_wherever_it_falls(self):
        data = b"status up_" + self.TITLE + b"min=0\r\n" + self.TITLE + b"x\r\n"
        for size in (1, 3, 7, len(data)):
            lines = watch.Lines()
            got = []
            for at in range(0, len(data), size):
                got += lines.feed(data[at:at + size])
            self.assertEqual(got, ["status up_min=0", "x"], size)

    def test_following_from_the_middle_of_a_title(self):
        lines = watch.Lines()
        self.assertEqual(lines.feed(self.TITLE[12:] + b"hello\n"), ["hello"])

    def test_an_unfinished_line_waits(self):
        lines = watch.Lines()
        self.assertEqual(lines.feed(b"one\ntw"), ["one"])
        self.assertEqual(lines.feed(b"o\n\r\n"), ["two"])

    def test_a_title_cut_off_does_not_swallow_what_follows(self):
        lines = watch.Lines()
        self.assertEqual(lines.feed(b"\x1b]0;cut off\r\n"), ["0;cut off"])
        self.assertEqual(lines.feed(b"status one\r\n"), ["status one"])
        self.assertEqual(lines.feed(self.TITLE + b"status two\r\n"),
                         ["status two"])
        self.assertEqual(lines.feed(b"\x1b]0;cut"), [])
        self.assertEqual(lines.feed(b" off\r\nthree\r\n"),
                         ["0;cut off", "three"])

    def test_bytes_that_are_not_text(self):
        self.assertEqual(watch.Lines().feed(b"a\xff\x00b\n"), ["a\ufffdb"])


def node(kind, name, *children, port=None):
    made = {"IOObjectClass": kind, "IORegistryEntryName": name,
            "IORegistryEntryChildren": list(children)}
    if port:
        made["IOCalloutDevice"] = port
    return made


def serial(interface, port):
    return node("IOUSBHostInterface", interface,
                node("IOSerialBSDClient", "IOSerialBSDClient", port=port))


class PortTests(unittest.TestCase):
    def test_only_circuitpython_consoles_even_behind_a_hub(self):
        board = node(
            "IOUSBHostDevice", "MatrixPortal S3",
            node("IOUSBHostInterface", "CircuitPython CDC control"),
            serial("CircuitPython CDC data", "/dev/cu.usbmodem1001"),
            serial("CircuitPython CDC2 data", "/dev/cu.usbmodem1003"))
        other = node("IOUSBHostDevice", "Some modem",
                     serial("CDC data", "/dev/cu.usbmodem0001"))
        hub = node("IOUSBHostDevice", "Hub", other, board)
        self.assertEqual(watch.circuitpython_ports(plistlib.dumps([hub])),
                         ["/dev/cu.usbmodem1001"])

    def test_a_listing_cut_short_is_no_board(self):
        for listing in (b"<?xml version='1.0'?><plist><array><dict>",
                        b"not a list at all"):
            with mock.patch.object(watch.subprocess, "run") as run:
                run.return_value.stdout = listing
                self.assertEqual(watch.find_ports(), [], listing)

    def test_nothing_plugged_in(self):
        self.assertEqual(watch.circuitpython_ports(b""), [])


class Stop(Exception):
    pass


class FollowTests(unittest.TestCase):
    """A pseudo-terminal stands in for the board's port."""

    def setUp(self):
        self.board, slave = os.openpty()
        self.path = os.ttyname(slave)
        self.addCleanup(os.close, slave)
        self.addCleanup(self.close_board)
        self.lines = []
        self.notes = []

    def close_board(self):
        if self.board is not None:
            os.close(self.board)
            self.board = None

    def test_reads_lines_and_sends_nothing_back(self):
        fd = watch.open_port(self.path)
        self.addCleanup(os.close, fd)
        os.write(self.board, b"one\r\n\x03two\r\n")
        watch.read_port(fd, self.path, self.lines.append,
                        lambda: len(self.lines) >= 2)
        self.assertEqual(self.lines, ["one", "two"])
        self.assertEqual(select.select([self.board], [], [], 0.2)[0], [])

    def test_carries_on_after_the_board_goes_away(self):
        looks = []

        def find():
            looks.append(1)
            return [self.path] if len(looks) != 2 else []

        def note(text):
            self.notes.append(text)
            if len(self.notes) == 1:
                os.write(self.board, b"hello\n")

        def emit(line):
            self.lines.append(line)
            self.close_board()

        def sleep(seconds):
            if len(looks) >= 3:
                raise Stop

        with self.assertRaises(Stop), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            watch.follow(None, emit, note, find=find, sleep=sleep)
        self.assertEqual(self.lines, ["hello"])
        self.assertEqual(self.notes[:2], ["port opened " + self.path,
                                          "port lost " + self.path])
        self.assertIn("waiting", err.getvalue())

    def test_will_not_follow_a_port_it_cannot_identify(self):
        def sleep(seconds):
            raise Stop

        with mock.patch.object(watch.glob, "glob",
                               return_value=["/dev/cu.usbmodem9"]), \
                mock.patch.object(watch, "open_port") as open_port, \
                contextlib.redirect_stderr(io.StringIO()) as err, \
                self.assertRaises(Stop):
            watch.follow(None, self.lines.append, self.notes.append,
                         find=lambda: [], sleep=sleep)
        open_port.assert_not_called()
        self.assertIn("--port", err.getvalue())


class CommandTests(unittest.TestCase):
    def test_summary_of_the_newest_log(self):
        with tempfile.TemporaryDirectory() as folder:
            for name, lines in (("watch-1.log", [status(0)]),
                                ("watch-2.log", a_day())):
                with open(os.path.join(folder, name), "w") as f:
                    f.write("\n".join(lines) + "\n")
            with mock.patch.object(watch, "LOG_DIR", folder), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                watch.main(["--summary"])
        self.assertIn("watch-2.log", out.getvalue())
        self.assertIn("145 status lines", out.getvalue())

    def test_stopping_the_watcher_is_noted_in_the_log(self):
        def follow(port, emit, note):
            emit("hello")
            raise KeyboardInterrupt

        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(watch, "follow", follow), \
                contextlib.redirect_stdout(io.StringIO()):
            path = os.path.join(folder, "a.log")
            watch.main(["--log", path])
            with open(path) as f:
                self.assertTrue(f.read().endswith(" # watcher stopped\n"))

    def test_summary_with_no_log_says_so(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(watch, "LOG_DIR", folder), \
                self.assertRaises(SystemExit) as stopped:
            watch.main(["--summary"])
        self.assertIn("no log", str(stopped.exception))


if __name__ == "__main__":
    unittest.main()
