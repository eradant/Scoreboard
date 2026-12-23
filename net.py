"""Wi-Fi, downloading, and the rules for when to fetch, reconnect and restart.

The board's modules are imported inside the functions, so that the rules can be
tested on the Mac. Nothing printed or raised here holds an address, as
addresses carry the home location and keys.
"""

import gc
import time

import config
import timeutil

_HEADERS = {"User-Agent": "curl/8.7.1"}
_NEVER = 1000000000  # how overdue a source is that has no data
_AGREE_SECONDS = 300  # two replies this close give the same time
_DOUBT_SECONDS = 300  # a date further off than this needs a second reply

_session = None
_pool = None
_doubted = None  # how far ahead the last reply's time was, if not believed


class FetchError(Exception):
    """A download that gave no data. The message is safe to print."""


class RateLimited(FetchError):
    """The service answered that it is being asked too often."""


def connected():
    import wifi
    return wifi.radio.connected


def connect():
    """Try once to join the network; True if it worked."""
    import os
    import wifi
    try:
        wifi.radio.connect(os.getenv("CIRCUITPY_WIFI_SSID"),
                           os.getenv("CIRCUITPY_WIFI_PASSWORD"),
                           timeout=config.WIFI_TIMEOUT)
    except Exception as error:  # the message is left out on purpose
        print("wifi connect failed:", type(error).__name__)
        return False
    return True


def reconnect():
    """Drop every socket and bounce the radio, to start again from scratch."""
    global _session
    import wifi
    import adafruit_connection_manager
    print("resetting the network")
    _session = None
    try:
        adafruit_connection_manager.connection_manager_close_all(
            release_references=True)
    except Exception as error:
        print("socket reset failed:", type(error).__name__)
    try:
        wifi.radio.enabled = False
        time.sleep(1)
        wifi.radio.enabled = True
    except Exception as error:
        print("radio bounce failed:", type(error).__name__)
    gc.collect()


def _new_connection():
    """The requests session, with no sockets left open from before."""
    global _session, _pool
    import wifi
    import adafruit_connection_manager
    import adafruit_requests
    if _session is None:
        _pool = adafruit_connection_manager.get_radio_socketpool(wifi.radio)
        context = adafruit_connection_manager.get_radio_ssl_context(wifi.radio)
        _session = adafruit_requests.Session(_pool, context)
    else:
        adafruit_connection_manager.connection_manager_close_all(_pool)
    gc.collect()
    return _session


def _set_clock(headers):
    """Set the clock from a reply's Date header, if it can be read.

    Once the clock is set, a date more than five minutes away from it is
    believed only if the next reply says the same: one server whose clock is
    wrong must not move it.
    """
    global _doubted
    import rtc
    try:
        for key, value in headers.items():
            if key.lower() == "date":
                epoch, now = timeutil.parse_http_date(value), int(time.time())
                ahead = epoch - now
                if (now >= config.TIME_KNOWN_EPOCH
                        and abs(ahead) > _DOUBT_SECONDS
                        and (_doubted is None
                             or abs(ahead - _doubted) > _AGREE_SECONDS)):
                    _doubted = ahead
                    print("clock not set: date far off")
                    return
                _doubted = None
                if abs(ahead) > 2:
                    rtc.RTC().datetime = time.localtime(epoch)
    except Exception as error:  # the reply itself is still good
        print("clock not set:", type(error).__name__)


def _request(source, settings, now):
    """(address, headers) to ask for a source's data.

    Raises KeyError if a setting that either needs is missing.
    """
    headers = dict(_HEADERS)
    extra = getattr(source, "headers", None)
    if extra:
        headers.update(extra(settings))
    return source.url(settings, now), headers


def fetch(source, settings):
    """Download and parse one source, setting the clock on the way.

    Raises FetchError, whatever went wrong.
    """
    response = None
    try:
        url, headers = _request(source, settings, int(time.time()))
        # A redirect would take a source's own headers, a key among them, along
        # to wherever it points.
        response = _new_connection().get(
            url, headers=headers, timeout=config.FETCH_TIMEOUT,
            allow_redirects=not hasattr(source, "headers"))
        if response.status_code == 429:
            raise RateLimited("status 429")
        if response.status_code != 200:
            raise FetchError("status %d" % response.status_code)
        _set_clock(response.headers)
        return source.parse(response.json(), settings)
    except FetchError:
        raise
    except Exception as error:
        raise FetchError(type(error).__name__)
    finally:
        if response is not None:
            try:
                response.close()
            except Exception as error:
                print("close failed:", type(error).__name__)


def usable(source, settings):
    """False if the source needs a setting that is not there."""
    try:
        _request(source, settings, config.TIME_KNOWN_EPOCH)
    except KeyError:
        return False
    return True


def service(source, settings):
    """The domain that a source comes from, such as "usgs.gov"."""
    url = _request(source, settings, config.TIME_KNOWN_EPOCH)[0]
    return ".".join(url.split("/")[2].split(".")[-2:])


def overdue(source, store, now):
    """Seconds since the source became due, or None if it is not due."""
    age = store.age(source.NAME, now)
    waited = _NEVER if age is None else age - source.REFRESH_S
    return waited if waited >= 0 else None


def urgent(source, store, now):
    """True if its data has expired or is about to, or there is none."""
    age = store.age(source.NAME, now)
    return age is None or age >= config.EXPIRE_SECONDS - config.URGENT_SECONDS


class Health:
    """Decides what to try next, and when to reconnect or restart.

    A source that fails waits longer each time. Once several sources in a row
    have failed, not all from one service, it is taken for an outage: they take
    turns at a slow pace until one succeeds. up is always the seconds since the board started,
    which unlike the time of day never jumps.
    """

    def __init__(self):
        self._waits = {}  # source name -> (failures in a row, up to try again)
        self._failed_at = 0  # up at the last failure
        self._reconnected_at = None
        self.start_over()

    def start_over(self):
        """Forget the failures in a row: one worked, or Wi-Fi is not there."""
        self._run = {}  # source name -> its service, for each that failed
        self._since = None  # up at the first of them

    def services_down(self):
        """How many services have failed since the last success."""
        return len(set(self._run.values()))

    def offline(self):
        return (len(self._run) >= config.OUTAGE_SOURCES
                and self.services_down() >= config.OUTAGE_SERVICES)

    def ok(self, source, up):
        if self.offline():  # the outage was to blame, not the sources
            latest = up + config.RECOVERY_SECONDS
            for name in self._run:
                failures, again = self._waits[name]
                self._waits[name] = (failures, min(again, latest))
        self._waits.pop(source.NAME, None)
        self.start_over()

    def failed(self, source, service, up, limited=False):
        """Note a failure; limited if the service asked for fewer requests."""
        failures = self._waits.get(source.NAME, (0, 0))[0]
        wait = 0
        if limited or not self.offline():
            waits = config.RETRY_SECONDS
            wait = waits[min(failures, len(waits) - 1)]
            failures += 1
        if limited:  # it did answer, so this says nothing of an outage
            wait = max(wait, source.REFRESH_S)
        else:
            self._run[source.NAME] = service
            if self._since is None:
                self._since = up
        self._waits[source.NAME] = (failures, up + wait)
        self._failed_at = up

    def remedy(self, up, has_data):
        """After a failure: "restart", "reconnect" or None.

        has_data says that some source in use still has data fit to show,
        which a restart would throw away.
        """
        if (self._since is not None and not has_data
                and up - self._since >= config.RESTART_SECONDS):
            return "restart"
        if self.offline() and (
                self._reconnected_at is None
                or up - self._reconnected_at >= config.RECONNECT_SECONDS):
            self._reconnected_at = up
            return "reconnect"
        return None

    def choose(self, sources, store, now, up):
        """(source, seconds overdue) to fetch next, or None.

        The longest overdue whose wait is over, those that failed last time
        after the rest, so that broken ones never hold up the others. In an
        outage the one tried least recently, whatever its wait.
        """
        offline = self.offline()
        if offline and up - self._failed_at < config.OUTAGE_RETRY_SECONDS:
            return None
        best, best_rank = None, None
        for source in sources:
            waited = overdue(source, store, now)
            failures, again = self._waits.get(source.NAME, (0, 0))
            if waited is None or (again > up and not offline):
                continue
            rank = -again if offline else (failures == 0, waited)
            if best is None or rank > best_rank:
                best, best_rank = (source, waited), rank
        return best
