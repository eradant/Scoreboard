"""The main loop: what to draw, when to download and what to do on failure.

The hardware and the network are handed in, so that all of this runs on the Mac.
device gives button(), show(), light(state), ms(),
sleep(seconds), epoch() and restart(). network is the net module or a stand-in.
"""

import gc

import config
import gfx
import net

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
        self._swept_at = None  # ms of the last try to get the time

    def now(self):
        """The epoch, or None while the clock has not been set."""
        epoch = self.device.epoch()
        return epoch if epoch >= config.TIME_KNOWN_EPOCH else None

    def _wanted(self):
        names = self.rotation.wanted(self.now())
        return [s for s in self.sources if s.NAME in names]

    def _join(self):
        """True if Wi-Fi is up, trying to join now and then if it is not."""
        if self.network.connected():
            return True
        ms = self.device.ms()
        if (self._joined_at is not None
                and ms - self._joined_at < config.WIFI_RETRY_SECONDS * 1000):
            return False
        self._joined_at = ms
        return self.network.connect()

    def _fetch(self, source):
        self.device.light("fetch")
        try:
            data = self.network.fetch(source, self.store.settings)
        except net.FetchError as error:
            print("fetch failed:", source.NAME, error)
            self.device.light("error")
            self.store.tried(source.NAME, self.device.epoch())
            names = [s.NAME for s in self._wanted()]
            action = self.health.failed(source.NAME, self.network.connected(),
                                        names)
            if action == "restart":
                print("every source is failing, restarting")
                self.device.restart()
            elif action == "reconnect":
                self.network.reconnect()
                self._joined_at = None  # join again straight away
            return
        self.store.put(source.NAME, data, self.device.epoch())
        self.health.ok()
        self.device.light("off")

    def _sweep(self):
        """Fetch everything the screens in season show, one after another."""
        for source in self._wanted():
            # The season is only known once a reply has given the time.
            if source in self._wanted() and self.network.connected():
                self._fetch(source)
        if self.now() is None and self.network.connected():
            self._fetch(self.time_source)

    def start(self):
        s = self.surface
        s.clear()
        s.text("LOADING", 64, 28, gfx.WHITE, 1, 0.5)
        self.device.show()
        if self._join():
            self._sweep()
        self.change()

    def _mark_stale(self, screen, now):
        names = screen.NEEDS + getattr(screen, "USES", ())
        for name in names:
            if (self.store.stale(name, now)
                    and not self.store.expired(name, now)):
                self.surface.rect(gfx.WIDTH - 2, gfx.HEIGHT - 2, 2, 2, gfx.SUN)  # amber
                return

    def change(self, by_button=False):
        """Put up the next screen, then download behind it if something is due.

        A button press gets its screen without waiting for a download.
        """
        now = self.now()
        screen = None
        if now is not None and not self.rotation.aurora_on:
            screen = self.rotation.alert(self.store, now)
        screen = screen or self.rotation.next(self.store, now)
        self._changed_at = self.device.ms()
        if screen is self.screen and screen.NAME == "aurora":
            return  # already running; drawing it again would make it jump
        self.screen = screen  # before draw, so that an error names it
        screen.draw(self.surface, self.store, now)
        if now is not None:
            self._mark_stale(screen, now)
        self.device.show()
        if not by_button and screen.NAME != "aurora":
            self._fetch_behind(screen)
            self._changed_at = self.device.ms()
        self._drawn_at = self.device.ms()

    def _fetch_behind(self, screen):
        """At most one download, while the new screen stands still."""
        if not self._join():
            return
        choice = self.health.choose(self._wanted(), self.store,
                                    self.device.epoch())
        if choice is None:
            return
        source, waited = choice
        if (getattr(screen, "STILL", False) or not config.FETCH_ONLY_ON_STILL
                or waited >= config.FETCH_OVERDUE_SECONDS):
            self._fetch(source)

    def _during_aurora(self):
        """Interrupt the motion only to get the time, or to keep data alive."""
        now = self.now()
        if now is None:
            ms = self.device.ms()
            if (self._swept_at is None
                    or ms - self._swept_at >= config.RETRY_SECONDS * 1000):
                if self._join():
                    self._swept_at = ms
                    self._sweep()
        else:
            source = net.urgent(self._wanted(), self.store, now)
            if source is not None and self._join():
                self._fetch(source)

    def step(self):
        """One frame: a button press, a change of screen or a bit of motion."""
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
                    and ms - self._changed_at >= config.SCREEN_SECONDS * 1000)):
            self.change()
            return
        self.screen.tick(self.surface, self.store, self.now(),
                         (ms - self._drawn_at) / 1000)
        self.device.show()
        if self.screen.NAME == "aurora":
            self._during_aurora()

    def run(self):
        """Never returns. A screen that crashes is passed over."""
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
