"""The main loop: what to draw, when to download and what to do on failure.

The hardware and the network are handed in, so that all of this runs on the Mac.
device gives button(), show(), light(state), ms(), sleep(seconds), epoch(),
restart(), free_memory() and reset_reason(). network is the net module or a
stand-in.

A status line is printed at start-up and every ten minutes after, for
tools/watch.py to read. Nothing private goes in it.
"""

import gc

import config
import gfx
import net
import timeutil

class App:
    def __init__(self, surface, store, rotation, sources, time_source, device,
                 network):
        """time_source is fetched for its date when nothing else gives one."""
        self.surface = surface
        self.store = store
        self.rotation = rotation
        self.device = device
        self.network = network
        self.sources = [s for s in sources if net.usable(s, store.settings)]
        self.time_source = time_source
        self.health = net.Health()
        self.screen = None  # the one on the panel
        self._changed_at = 0  # ms, when its ten seconds began
        self._drawn_at = 0  # ms, when its motion began
        self._joined_at = None  # ms of the last attempt to join Wi-Fi
        self._looked_at = 0  # ms when Aurora last looked for downloads
        self._booted_at = device.ms()
        self._seen = None  # what the panel's picture was drawn from
        self._strikes = {}  # screen name -> (failed turns running, ms)
        self._shown = set()  # names of the screens put up since start-up
        self._reported_at = None  # ms of the last status line
        # Since the last status line:
        self._ok = 0  # downloads
        self._failed = 0
        self._longest_ms = 0  # the longest one frame has taken

    def now(self):
        """The epoch, or None while the clock has not been set."""
        epoch = self.device.epoch()
        return epoch if epoch >= config.TIME_KNOWN_EPOCH else None

    def _uptime(self):
        return (self.device.ms() - self._booted_at) // 1000

    def _wanted(self):
        """The sources in use, and the one for the time until it is known."""
        now = self.now()
        names = self.rotation.wanted(now)
        return [s for s in self.sources
                if s.NAME in names or (now is None and s is self.time_source)]

    def _join(self):
        """True if Wi-Fi is up, trying to join now and then if it is not."""
        if self.network.connected():
            return True
        ms = self.device.ms()
        if (self._joined_at is not None
                and ms - self._joined_at < config.WIFI_RETRY_SECONDS * 1000):
            return False
        # The first try after reconnect() can miss a network that is there.
        again = self._joined_at is not None
        self._joined_at = ms
        joined = self.network.connect()
        if again and not joined:
            self.health.start_over()
        return joined

    def _fetch(self, source):
        self.device.light("fetch")
        try:
            data = self.network.fetch(source, self.store.settings)
        except net.FetchError as error:
            print("fetch failed:", source.NAME, error)
            self._failed += 1
            self.device.light("error")
            up = self._uptime()
            self.health.failed(
                source, net.service(source, self.store.settings), up,
                isinstance(error, net.RateLimited))
            if not self.network.connected():
                self.health.start_over()
                return
            epoch = self.device.epoch()
            action = self.health.remedy(
                up, any(not self.store.expired(s.NAME, epoch)
                        for s in self._wanted()))
            if action == "restart":
                print("nothing left to show from any source, restarting")
                self.device.restart()
            elif action == "reconnect":
                self.network.reconnect()
                self._joined_at = None  # join again straight away
            return
        self._ok += 1
        self.store.put(source.NAME, data, self.device.epoch())
        self.health.ok(source, self._uptime())
        self.device.light("off")

    def _sweep(self):
        """Fetch everything in use, one after another.

        It ends early once two services in a row have failed, as the network
        may be down; the rest are then fetched behind the screens.
        """
        tried = set()
        while self.health.services_down() < config.OUTAGE_SERVICES:
            # Asked anew each time: a reply with the time gives the season.
            left = [s for s in self._wanted() if s.NAME not in tried]
            if not left or not self._join():
                return
            source = left[0]
            if tried and self.time_source in left and self.now() is None:
                source = self.time_source  # the first one gave no time
            tried.add(source.NAME)
            self._fetch(source)

    def start(self):
        """Show LOADING, fetch everything and put up the first screen."""
        try:
            self._start()
        finally:  # the reset reason is wanted even if this failed
            self._report()

    def _start(self):
        s = self.surface
        s.clear()
        s.text("LOADING", 64, 28, gfx.WHITE, 1, 0.5)
        self.device.show()
        self.rotation.prepare()  # slow work, while LOADING is up
        if self._join():
            self._sweep()
        self.change()
        self._looked_at = self.device.ms()

    def _report(self):
        """Print the status line and start counting again."""
        ms = self.device.ms()
        # A screen whose source lacks its setting can never be shown.
        usable = tuple(source.NAME for source in self.sources)
        missing = [name for name in self.rotation.in_season(self.now(), usable)
                   if name not in self._shown]
        line = ("status up_min=%d free=%d ok=%d failed=%d frame_ms=%d"
                " shown=%d missing=%s" % (
                    (ms - self._booted_at) // 60000, self.device.free_memory(),
                    self._ok, self._failed, self._longest_ms,
                    len(self._shown), ",".join(missing) or "none"))
        if self._reported_at is None:  # why the board started, once
            line += " reset=" + self.device.reset_reason()
        print(line)
        self._reported_at = ms
        self._ok = self._failed = self._longest_ms = 0

    def _mark_stale(self, screen, now):
        names = screen.NEEDS + getattr(screen, "USES", ())
        for name in names:
            if (self.store.stale(name, now)
                    and not self.store.expired(name, now)):
                self.surface.rect(gfx.WIDTH - 2, gfx.HEIGHT - 2, 2, 2,
                                  gfx.SUN)  # amber
                return

    def _aside(self, screen):
        """True while a screen that keeps failing is left out."""
        strikes, at = self._strikes.get(screen.NAME, (0, 0))
        return (strikes >= config.SCREEN_STRIKES
                and self.device.ms() - at < config.SCREEN_ASIDE_SECONDS * 1000)

    def _strike(self, screen, error):
        strikes = self._strikes.get(screen.NAME, (0, 0))[0] + 1
        self._strikes[screen.NAME] = (strikes, self.device.ms())
        # The type only: a message could repeat a private setting.
        print("error:", type(error).__name__, "on", screen.NAME)
        self.screen = None

    def _looks(self, screen, now):
        """Changes when a screen's picture would, its own motion aside."""
        if now is None or screen.NAME == "aurora":
            return None
        readings = []
        for name in screen.NEEDS + getattr(screen, "USES", ()):
            age = self.store.age(name, now)
            readings.append(None if age is None else
                            (now - age, self.store.stale(name, now),
                             self.store.expired(name, now)))
        # The quarter hour, as ages and times of day change what is drawn.
        return (timeutil.local(now)[:3], now // config.REDRAW_SECONDS,
                tuple(readings))

    def _put_up(self, screen, now, resumed=False):
        """Draw a screen unless it is up already; False if it fails to.

        resumed means it carries on the turn that Aurora interrupted.
        """
        looks = self._looks(screen, now)
        # A screen with advance() shows something new on each turn.
        advance = None if resumed else getattr(screen, "advance", None)
        if not advance and screen is self.screen and looks == self._seen:
            return True
        self.screen = screen
        try:
            if advance:
                advance(self.store, now)
            screen.draw(self.surface, self.store, now)
        except Exception as error:
            if screen.NAME == "aurora":
                raise  # there is nothing to stand in for it
            self._strike(screen, error)
            return False
        self._shown.add(screen.NAME)
        self._seen = looks
        self._drawn_at = None  # its motion has yet to start
        if now is not None:
            self._mark_stale(screen, now)
        self.device.show()
        return True

    def _show_next(self, now):
        """Put up the next screen that works, or Aurora if none does."""
        screen = None
        if now is not None:
            screen = self.rotation.alert(self.store, now, self._aside,
                                         self._strike)
        failed = set()
        for _ in range(len(config.EVERY_LOOP) + len(config.TAKE_TURNS)):
            resumed = False
            if screen is None:
                screen = self.rotation.next(self.store, now)
                resumed = self.rotation.resumed
            if screen.NAME not in failed and not self._aside(screen):
                if self._put_up(screen, now, resumed):
                    return
                failed.add(screen.NAME)
            screen = None
        self._put_up(self.rotation.fallback(), now)

    def _turn_ms(self):
        """How long the screen on the panel stays; alerts stay longer."""
        return getattr(self.screen, "SECONDS", config.SCREEN_SECONDS) * 1000

    def change(self, by_button=False):
        """Put up the next screen, then download behind it if something is due.

        A button press gets its screen without waiting for a download.
        """
        ms = self.device.ms()
        if (self.screen is not None
                and ms - self._changed_at >= self._turn_ms()):
            self._strikes.pop(self.screen.NAME, None)  # it had a good turn
        self._changed_at = ms
        now = self.now()
        self._show_next(now)
        redrawn = self._drawn_at is None
        aurora = self.screen.NAME == "aurora"
        # Aurora only standing in is waiting for data, so it downloads too.
        standing_in = aurora and not self.rotation.aurora_on and now is not None
        if not by_button and (standing_in or not aurora):
            self._fetch_due(self._wanted(), standing_in)
            self._changed_at = self.device.ms()
        if redrawn:
            self._drawn_at = self.device.ms()

    def _fetch_due(self, sources, at_once):
        """At most one download, of a source that is due.

        Unless at_once, it waits for a screen that stands still, though not
        for long.
        """
        choice = self.health.choose(sources, self.store, self.device.epoch(),
                                    self._uptime())
        if choice is None:
            return
        source, waited = choice
        if ((at_once or getattr(self.screen, "STILL", False)
                or not config.FETCH_ONLY_ON_STILL
                or waited >= config.FETCH_OVERDUE_SECONDS)
                and self._join()):
            self._fetch(source)

    def _during_aurora(self):
        """Interrupt the motion only to get the time, or to keep data alive.

        When Aurora only stands in for the others, change() downloads.
        """
        if self.now() is not None and not self.rotation.aurora_on:
            return
        if self.device.ms() - self._looked_at < config.SCREEN_SECONDS * 1000:
            return
        epoch = self.device.epoch()
        self._fetch_due([s for s in self._wanted()
                         if net.urgent(s, self.store, epoch)], True)
        self._looked_at = self.device.ms()

    def step(self):
        """One frame, timed, then the status line if it is due."""
        began = self.device.ms()
        self._frame()
        ms = self.device.ms()
        self._longest_ms = max(self._longest_ms, ms - began)
        since = self._booted_at if self._reported_at is None else self._reported_at
        if ms - since >= config.STATUS_SECONDS * 1000:
            self._report()

    def _frame(self):
        """A button press, a change of screen or a bit of motion."""
        key = self.device.button()
        if key is not None:
            press = (self.rotation.press_up if key == "up"
                     else self.rotation.press_down)
            press(self.now())
            self.change(by_button=True)
            return
        ms = self.device.ms()
        if (self.screen is None
                or (not self.rotation.aurora_on
                    and ms - self._changed_at >= self._turn_ms())):
            self.change()
            return
        # Wrapped while still an integer, to keep the fraction exact.
        elapsed = (ms - self._drawn_at) % config.MOTION_WRAP_MS
        try:
            self.screen.tick(self.surface, self.store, self.now(),
                             elapsed / 1000)
            self.device.show()
        except Exception as error:
            if self.screen.NAME == "aurora":
                raise
            self._strike(self.screen, error)
            return
        if self.screen.NAME == "aurora":
            self._during_aurora()

    def run(self):
        """Never returns. Screens that fail are dealt with in change and step;
        this catches the rest."""
        errors = 0
        started = False
        while True:
            began = self.device.ms()
            try:
                if not started:
                    started = True
                    self.start()
                else:
                    self.step()
                errors = 0
            except Exception as error:
                # The type only: a message could repeat a private setting.
                print("error:", type(error).__name__, "on",
                      self.screen.NAME if self.screen else "a new screen")
                self.screen = None
                errors += 1
                if errors >= config.RESTART_AFTER:
                    self.device.restart()
                gc.collect()
                self.device.sleep(1)
            spent = (self.device.ms() - began) / 1000
            self.device.sleep(max(0.005, config.FRAME_SECONDS - spent))
