"""
Base class for periodic polling feeds.

Each poller runs in a daemon thread, fetching data at a configured interval.
Gracefully handles network errors and server unavailability.
"""

from __future__ import annotations
import logging
import random
import threading
import time
from typing import Optional

log = logging.getLogger(__name__)

# Fraction of `interval` added as random jitter on each sleep. 10% is
# enough to break lockstep polling patterns across pollers (and across
# multiple deployed instances) without meaningfully slowing refresh.
# Upstream feed operators call this out as good-citizen behaviour: a
# small random offset prevents every client hammering the server at
# the same instant each minute.
_JITTER_FRAC = 0.10


class BasePoller:
    """
    Background polling thread.

    Subclasses implement `poll_once()` which is called every `interval` seconds.

    Warm-up: on a cold start, round-robin pollers take `N * interval` seconds
    to populate every feed for the first time (e.g. 21 rail stations at 15s
    each = 5:15). To shorten that without abandoning the normal pace afterwards,
    subclasses can pass `warmup_interval` (the faster gap between ticks) and
    `warmup_ticks` (how many ticks to spend at that faster pace — typically
    one full pass over the subclass's feed list). Once those ticks are done
    the loop switches to `interval` permanently.
    """

    def __init__(self, name: str, interval: float,
                 warmup_interval: Optional[float] = None,
                 warmup_ticks: int = 0):
        self.name = name
        self.interval = interval
        self.warmup_interval = (warmup_interval
                                if warmup_interval is not None
                                else interval)
        self._warmup_ticks_remaining = warmup_ticks
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._running = False
        self._consecutive_errors = 0
        self._max_backoff = 300  # Max 5 minutes between retries on error

    def start(self) -> None:
        if self._running:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop,
            name=f"poller-{self.name}",
            daemon=True,
        )
        self._running = True
        self._thread.start()
        log.info("Started poller: %s (interval=%ds)", self.name, self.interval)

    def stop(self) -> None:
        self._stop_event.set()
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
        log.info("Stopped poller: %s", self.name)

    @property
    def is_running(self) -> bool:
        return self._running and self._thread is not None and self._thread.is_alive()

    def poll_once(self) -> None:
        """Subclasses implement this to perform one poll cycle."""
        raise NotImplementedError

    def _run_loop(self) -> None:
        log.info("Poller %s starting loop", self.name)
        while not self._stop_event.is_set():
            try:
                self.poll_once()
                self._consecutive_errors = 0
            except Exception as e:
                self._consecutive_errors += 1
                backoff = min(
                    self.interval * (2 ** self._consecutive_errors),
                    self._max_backoff,
                )
                log.warning("Poller %s error (#%d): %s — backing off %.0fs",
                            self.name, self._consecutive_errors, e, backoff)
                self._stop_event.wait(timeout=backoff)
                continue

            # Pick the tick interval for the next sleep. During warm-up we
            # use the faster gap to prime the store quickly; once we've spent
            # the configured number of fast ticks we switch to the normal
            # interval for the rest of the process lifetime.
            if self._warmup_ticks_remaining > 0:
                self._warmup_ticks_remaining -= 1
                tick_interval = self.warmup_interval
                if self._warmup_ticks_remaining == 0:
                    log.info("Poller %s warm-up complete — "
                             "switching to %ds interval",
                             self.name, self.interval)
            else:
                tick_interval = self.interval

            # Positive-only jitter: we never sleep less than the configured
            # interval (so we never exceed the target request rate), but each
            # tick gets a small random extra delay to desynchronise from any
            # other caller on the same cadence.
            jitter = random.uniform(0, tick_interval * _JITTER_FRAC)
            self._stop_event.wait(timeout=tick_interval + jitter)

        self._running = False
        log.info("Poller %s loop exited", self.name)
