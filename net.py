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
_NEVER = 1000000000  # how overdue a source is that has never been tried

_session = None
_pool = None


class FetchError(Exception):
    """A download that gave no data. The message is safe to print."""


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
    """Set the clock from a reply's Date header, if it can be read."""
    import rtc
    try:
        for key, value in headers.items():
            if key.lower() == "date":
                epoch = timeutil.parse_http_date(value)
                if abs(epoch - int(time.time())) > 2:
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
        response = _new_connection().get(url, headers=headers,
                                         timeout=config.FETCH_TIMEOUT)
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


def overdue(source, store, now):
    """Seconds since the source became due, or None if it is not due."""
    age = store.age(source.NAME, now)
    waited = _NEVER if age is None else age - source.REFRESH_S
    failed = store.since_failure(source.NAME, now)
    if failed is not None:
        waited = min(waited, failed - config.RETRY_SECONDS)
    return waited if waited >= 0 else None


def due(sources, store, now):
    """The source that has been due longest, or None."""
    best, longest = None, -1
    for source in sources:
        waited = overdue(source, store, now)
        if waited is not None and waited > longest:
            best, longest = source, waited
    return best


def urgent(sources, store, now):
    """A source whose data is about to expire and can be tried now, or None."""
    for source in sources:
        age = store.age(source.NAME, now)
        failed = store.since_failure(source.NAME, now)
        if (age is not None
                and config.EXPIRE_SECONDS - config.URGENT_SECONDS <= age
                <= config.EXPIRE_SECONDS
                and (failed is None or failed >= config.RETRY_SECONDS)):
            return source
    return None


class Health:
    """Counts failures since the last success, to reconnect or restart."""

    def __init__(self):
        self.ok()

    def ok(self):
        self._failures = 0
        self._failing = set()  # sources that have failed in this round
        self._rounds = 0

    def failed(self, name, wifi_up, names, has_data, uptime):
        """Count a failure; "restart", "reconnect" or None.

        names are all the sources in use; a round is over once each has failed.
        has_data says that one of them still has data fit to show, which a
        restart would throw away. uptime is in seconds.
        """
        self._failures += 1
        if wifi_up:
            self._failing.add(name)
            if all(n in self._failing for n in names):
                self._rounds += 1
                self._failing = set()
        if (wifi_up and not has_data
                and self._rounds >= config.RESTART_ROUNDS
                and uptime >= config.RESTART_UPTIME_SECONDS):
            return "restart"
        if self._failures % config.RECONNECT_AFTER == 0:
            return "reconnect"
        return None

    def choose(self, sources, store, now):
        """(source, seconds it has waited) to fetch next, or None.

        While downloads are failing, a source that has not failed yet is tried
        even before it is due, to tell one broken source from a broken network.
        One that has been due for longer still goes first.
        """
        source = due(sources, store, now)
        waited = -1 if source is None else overdue(source, store, now)
        ages = [store.since_failure(name, now) for name in self._failing]
        ages = [age for age in ages if age is not None]
        if ages and min(ages) >= config.RETRY_SECONDS:
            probe_waited = min(ages) - config.RETRY_SECONDS
            if probe_waited >= waited:
                for probe in sources:
                    if probe.NAME not in self._failing:
                        return probe, probe_waited
        return None if source is None else (source, waited)
