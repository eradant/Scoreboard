"""Which screen comes next: loops, seasons, alerts and the two buttons."""

import timeutil


def _report(screen, error):
    # The type only: a message could repeat a private setting.
    print("error:", type(error).__name__, "on", screen.NAME)


class Rotation:
    def __init__(self, config, screens):
        """screens holds the screen modules that exist, Aurora among them."""
        self._config = config
        self._screens = {screen.NAME: screen for screen in screens}
        self._queue = []  # names left in this loop
        self._turn = 0  # where TAKE_TURNS carries on in the next loop
        self._current = None  # the screen last given out, Aurora aside
        self._resume = None  # to show again after Aurora
        self._standing_in = False  # Aurora is up only for want of another
        self.aurora_on = False
        self.resumed = False  # next() went back to the interrupted screen
        self._alert = None  # (name, subjects) of the alert that is up
        self._after_alert = False  # no screen has been shown since an alert
        self._alerted = {}  # alert name -> epoch it was last shown
        self._silenced = {}  # (alert name, subject) -> local date of the UP

    def _in_season(self, name, month):
        c = self._config
        if name in c.SNOW_SCREENS or name in c.SNOW_ALERTS:
            return month in c.SNOW_MONTHS
        if name in c.FIRE_SCREENS:
            return month in c.FIRE_MONTHS
        return True

    def _ready(self, name, store, now):
        screen = self._screens.get(name)
        if screen is None or any(store.expired(source, now)
                                 for source in screen.NEEDS):
            return False
        # A screen with ready() can have nothing to show whatever has arrived.
        ready = getattr(screen, "ready", None)
        return ready is None or ready(store, now)

    def _every_loop(self, month):
        c = self._config
        names = c.EVERY_LOOP
        if month not in c.SNOW_MONTHS:
            names = tuple(c.OFF_SEASON_SWAP.get(name, name) for name in names)
        if month in c.FIRE_MONTHS:
            names += c.FIRE_EVERY_LOOP
        return names

    def _loop(self, store, now):
        """The every-loop screens, then the next few that take turns."""
        month = timeutil.local(now)[1]
        every = self._every_loop(month)
        loop = [name for name in every if self._ready(name, store, now)]
        turns = self._config.TAKE_TURNS
        start, taken = self._turn, 0
        for step in range(len(turns)):
            name = turns[(start + step) % len(turns)]
            if (name not in every and self._in_season(name, month)
                    and self._ready(name, store, now)):
                loop.append(name)
                self._turn = (start + step + 1) % len(turns)
                taken += 1
                if taken == self._config.TURNS_PER_LOOP:
                    break
        return loop

    def prepare(self):
        """Let each screen that has slow work to do once do it now."""
        for screen in self._screens.values():
            prepare = getattr(screen, "prepare", None)
            if prepare:
                prepare()

    def next(self, store, now):
        """The screen to show now; Aurora when now is None or nothing is ready."""
        self.resumed = False
        self._alert = None
        if self.aurora_on:
            return self._screens["aurora"]
        if now is None:
            return self.fallback()
        name, self._resume = self._resume, None
        self.resumed = name is not None and self._ready(name, store, now)
        if not self.resumed:
            name = self._next_in_loop(store, now)
        if name is None:
            return self.fallback()
        self._current = name
        self._standing_in = False
        self._after_alert = False
        return self._screens[name]

    def fallback(self):
        """Aurora, to stand in when no other screen can be shown."""
        self._standing_in = True
        self._after_alert = False
        return self._screens["aurora"]

    def _next_in_loop(self, store, now):
        for _ in range(2):  # what is left of this loop, then a new one
            while self._queue:
                name = self._queue.pop(0)
                if self._ready(name, store, now):
                    return name
            self._queue = self._loop(store, now)
        return None

    def press_up(self, now):
        """Move on: the next call of next() gives the following screen.

        An alert that is up is silenced until local midnight.
        """
        if self._alert:
            name, subjects = self._alert
            for subject in subjects:
                self._silenced[name, subject] = timeutil.local(now)[:3]
            self._alert = None
        self.aurora_on = False
        self._resume = None

    def press_down(self, now):
        """Aurora on, or off and back to the screen it interrupted."""
        if self._standing_in:
            return  # it is up already, and must not stay on once others can show
        self.aurora_on = not self.aurora_on
        if self._alert:
            self._alert = None
            self._current = None  # so that Aurora off moves on
        self._resume = None if self.aurora_on else self._current

    def alert(self, store, now, aside=lambda screen: False, strike=_report):
        """The alert to show instead of the next screen, or None.

        At least one screen comes between two alerts, and none takes the place
        of the screen that Aurora is about to give back. An alert for which
        aside() is true is left out; strike() is told of one that raises.
        """
        if self.aurora_on or self._after_alert or self._resume is not None:
            return None
        today = timeutil.local(now)[:3]
        month = today[1]
        for name in self._config.ALERT_SCREENS:
            screen = self._screens.get(name)
            last = self._alerted.get(name)
            since = None if last is None else timeutil.age(last, now)
            if (screen is None or not self._in_season(name, month)
                    or aside(screen)
                    or (since is not None
                        and since < self._config.ALERT_EVERY_SECONDS)):
                continue
            try:
                found = screen.subjects(store, now)
            except Exception as error:
                strike(screen, error)
                continue
            subjects = [subject for subject in found
                        if self._silenced.get((name, subject)) != today]
            if subjects:
                choose = getattr(screen, "choose", None)
                if choose:
                    choose(subjects[0])
                self._alert = (name, subjects)
                self._alerted[name] = now
                self._after_alert = True
                self._standing_in = False
                return screen
        return None

    def in_season(self, now, sources=None):
        """Names, sorted, of the screens that take turns at this time of year.

        Alerts and Aurora are not among them. Given the names of the sources
        that can be used, neither is a screen that needs any other. With now
        unknown (None), those of every season.
        """
        month = None if now is None else timeutil.local(now)[1]
        aside = self._config.ALERT_SCREENS + ("aurora",)
        return sorted(name for name, screen in self._screens.items()
                      if name not in aside
                      and (sources is None or all(
                          source in sources for source in screen.NEEDS))
                      and (month is None or self._in_season(name, month)))

    def wanted(self, now):
        """Names of the sources that the screens in season show.

        With now unknown (None), those of every screen.
        """
        month = None if now is None else timeutil.local(now)[1]
        names = set()
        for name, screen in self._screens.items():
            if month is None or self._in_season(name, month):
                names.update(screen.NEEDS)
                names.update(getattr(screen, "USES", ()))
        return names
