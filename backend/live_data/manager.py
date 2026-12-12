"""
TransportFeedManager — orchestrates all live data feeds.

Singleton that manages the lifecycle of:
  - HTTP pollers (bus, rail departures, weather, road VMS)
  - STOMP streaming listener (TRUST, TD, VSTP, TSR)
  - Reference data loading (CORPUS, SMART, delay codes)
  - Periodic cache eviction

Usage:
    from live_data import TransportFeedManager

    manager = TransportFeedManager()
    manager.start()        # Start all feeds in background threads
    manager.store          # Access the shared data store
    manager.stop()         # Graceful shutdown
"""

from __future__ import annotations
import gzip
import json
import logging
import os
import sqlite3
import threading
import time
from typing import Optional

from live_data.store import DataStore
from live_data.history import HistoryStore
from live_data.client import fetch, fetch_json, stream_large_file
from live_data.config import (
    RAIL_CORPUS_PATH,
    RAIL_SMART_PATH,
    RAIL_DELAY_CODES_PATH,
    NAPTAN_PATH,
    HTTP_TIMEOUT_LARGE,
    CACHE_TTL_REFERENCE,
    CACHE_TTL_STATIC,
)
from live_data.disk_cache import disk_cache_load, disk_cache_save
from live_data.parsers.reference import (
    parse_corpus,
    build_corpus_indices,
    parse_smart,
    parse_delay_codes,
)
from live_data.parsers.naptan import parse_naptan_xml
from live_data.feeds.bus_poller import BusLivePoller
from live_data.feeds.rail_poller import RailDeparturePoller
from live_data.feeds.weather_poller import WeatherPoller
from live_data.feeds.road_poller import RoadVMSPoller
from live_data.feeds.stomp_listener import StompFeedListener

log = logging.getLogger(__name__)


class TransportFeedManager:
    """
    Central coordinator for all live transport data feeds.

    Manages background threads for polling and streaming, loads reference
    data on startup, and provides the shared DataStore for API routes
    to read from.
    """

    def __init__(self):
        self.store = DataStore()
        # Rolling 7-day history lives alongside the other cached artefacts
        # under live_data/.cache/ so a single .gitignore rule covers it.
        # On an SMB/CIFS home drive (Lancaster VDI) SQLite can't take the
        # byte-range locks it needs, so fall back to /tmp — same rationale
        # as AccountDB. The history is regenerated from feeds on startup,
        # so losing it across sessions is harmless.
        cache_dir = os.path.join(os.path.dirname(__file__), ".cache")
        primary_history = os.path.join(cache_dir, "history.db")
        try:
            self.history = HistoryStore(primary_history)
        except sqlite3.OperationalError as exc:
            fallback_history = os.path.join(
                "/tmp",
                f"scc200-8-2-history-{os.environ.get('USER', 'default')}.db",
            )
            log.warning(
                "SQLite can't lock %s (%s); using %s instead",
                primary_history, exc, fallback_history,
            )
            self.history = HistoryStore(fallback_history)
        self._bus_poller: Optional[BusLivePoller] = None
        self._rail_poller: Optional[RailDeparturePoller] = None
        self._weather_poller: Optional[WeatherPoller] = None
        self._road_poller: Optional[RoadVMSPoller] = None
        self._stomp: Optional[StompFeedListener] = None
        self._eviction_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._started = False

    def start(self, load_reference: bool = True,
              enable_stomp: bool = True,
              enable_bus: bool = True,
              enable_rail: bool = True,
              enable_weather: bool = True,
              enable_road: bool = True) -> None:
        """
        Start all enabled feed handlers in background threads.

        Args:
            load_reference: Load CORPUS/SMART/delay codes on startup
            enable_stomp: Start STOMP listener for TRUST/TD feeds
            enable_bus: Start bus live position poller
            enable_rail: Start rail departure board poller
            enable_weather: Start weather poller
            enable_road: Start road VMS poller
        """
        if self._started:
            log.warning("TransportFeedManager already started")
            return

        log.info("Starting TransportFeedManager...")
        self._stop_event.clear()

        # 1. Load reference data (blocking, needed before live feeds)
        if load_reference:
            self._load_reference_data()

        # 2. Start HTTP pollers
        if enable_bus:
            self._bus_poller = BusLivePoller(self.store)
            self._bus_poller.start()

        if enable_rail:
            self._rail_poller = RailDeparturePoller(self.store)
            self._rail_poller.start()

        if enable_weather:
            self._weather_poller = WeatherPoller(self.store)
            self._weather_poller.start()

        if enable_road:
            self._road_poller = RoadVMSPoller(self.store)
            self._road_poller.start()

        # 3. Start STOMP streaming listener
        if enable_stomp:
            self._stomp = StompFeedListener(
                self.store,
                history=self.history,
                stanox_to_crs=self.stanox_to_crs,
            )
            self._stomp.start()

        # 4. Start periodic eviction
        self._eviction_thread = threading.Thread(
            target=self._eviction_loop,
            name="cache-eviction",
            daemon=True,
        )
        self._eviction_thread.start()

        self._started = True
        log.info("TransportFeedManager started successfully")

    def stop(self) -> None:
        """Gracefully stop all feeds and clean up."""
        if not self._started:
            return

        log.info("Stopping TransportFeedManager...")
        self._stop_event.set()

        for poller in [self._bus_poller, self._rail_poller,
                       self._weather_poller, self._road_poller]:
            if poller:
                poller.stop()

        if self._stomp:
            self._stomp.stop()

        if self._eviction_thread and self._eviction_thread.is_alive():
            self._eviction_thread.join(timeout=5)

        try:
            self.history.close()
        except Exception:
            pass

        self._started = False
        log.info("TransportFeedManager stopped")

    def status(self) -> dict:
        """Return operational status of all feed handlers."""
        status = {
            "started": self._started,
            "store": self.store.summary(),
            "feeds": {},
        }

        if self._bus_poller:
            status["feeds"]["bus_live"] = {
                "running": self._bus_poller.is_running,
                "interval": self._bus_poller.interval,
            }
        if self._rail_poller:
            status["feeds"]["rail_departures"] = {
                "running": self._rail_poller.is_running,
                "interval": self._rail_poller.interval,
            }
        if self._weather_poller:
            status["feeds"]["weather"] = {
                "running": self._weather_poller.is_running,
                "interval": self._weather_poller.interval,
            }
        if self._road_poller:
            status["feeds"]["road_vms"] = {
                "running": self._road_poller.is_running,
                "interval": self._road_poller.interval,
            }
        if self._stomp:
            status["feeds"]["stomp"] = self._stomp.stats

        return status

    # -------------------------------------------------------------------
    # Reference data loading
    # -------------------------------------------------------------------
    @staticmethod
    def _fetch_ref_json(path: str) -> dict | list:
        """Fetch reference JSON, decompressing gzip if needed."""
        resp = fetch(path, timeout=HTTP_TIMEOUT_LARGE)
        content = resp.content
        # Server may return raw gzip (Content-Type: binary/octet-stream)
        if content[:2] == b'\x1f\x8b':
            content = gzip.decompress(content)
        return json.loads(content)

    def _load_reference_data(self) -> None:
        """Load CORPUS, SMART, and delay codes into the store.

        Checks the disk cache first — only fetches from the network when the
        cached copy is older than CACHE_TTL_REFERENCE (24 h). If the refresh
        fails (e.g. Lancaster's proxy is serving an expired AWS signed URL),
        fall back to the stale cache rather than running with no reference
        data at all.
        """
        # CORPUS — we only need the string lookup indices at runtime
        try:
            log.info("Loading CORPUS...")
            lookup = disk_cache_load("corpus_lookup", max_age=CACHE_TTL_REFERENCE)

            if lookup is None:
                try:
                    raw = self._fetch_ref_json(RAIL_CORPUS_PATH)
                    corpus = parse_corpus(raw)
                    indices = build_corpus_indices(corpus)
                    lookup = {
                        "stanox_to_crs": indices["stanox_to_crs"],
                        "crs_to_stanox": indices["crs_to_stanox"],
                        "stanox_to_name": {
                            k: v.nlc_desc or v.nlc_desc16 or v.tiploc
                            for k, v in corpus.items()
                        },
                    }
                    disk_cache_save("corpus_lookup", lookup)
                except Exception as fetch_exc:
                    # Upstream unavailable — accept whatever's on disk,
                    # however old. Stale indices are much better than none.
                    lookup = disk_cache_load("corpus_lookup", max_age=float("inf"))
                    if lookup is None:
                        raise
                    log.warning(
                        "CORPUS refresh failed (%s) — using stale cache",
                        fetch_exc,
                    )

            # Store as indices the rest of the code expects
            self.store.set_reference("corpus_indices", lookup)
            log.info("CORPUS loaded: %d stanox-to-crs mappings",
                     len(lookup.get("stanox_to_crs", {})))
        except Exception as e:
            log.error("Failed to load CORPUS: %s", e)

        # SMART — store raw JSON from server, re-parse is cheap
        try:
            log.info("Loading SMART...")
            smart_raw = disk_cache_load("smart_raw", max_age=CACHE_TTL_REFERENCE)

            if smart_raw is None:
                try:
                    smart_raw = self._fetch_ref_json(RAIL_SMART_PATH)
                    disk_cache_save("smart_raw", smart_raw)
                except Exception as fetch_exc:
                    smart_raw = disk_cache_load("smart_raw", max_age=float("inf"))
                    if smart_raw is None:
                        raise
                    log.warning(
                        "SMART refresh failed (%s) — using stale cache",
                        fetch_exc,
                    )

            smart = parse_smart(smart_raw)
            self.store.set_reference("smart", smart)
            total = sum(len(v) for v in smart.values())
            log.info("SMART loaded: %d entries across %d TD areas",
                     total, len(smart))
        except Exception as e:
            log.error("Failed to load SMART: %s", e)

        # Delay codes (small, but still worth caching)
        try:
            log.info("Loading delay codes...")
            codes = disk_cache_load("delay_codes", max_age=CACHE_TTL_REFERENCE)

            if codes is None:
                try:
                    raw = fetch_json(RAIL_DELAY_CODES_PATH)
                    codes = parse_delay_codes(raw)
                    disk_cache_save("delay_codes", codes)
                except Exception as fetch_exc:
                    codes = disk_cache_load("delay_codes", max_age=float("inf"))
                    if codes is None:
                        raise
                    log.warning(
                        "Delay codes refresh failed (%s) — using stale cache",
                        fetch_exc,
                    )

            self.store.set_reference("delay_codes", codes)
            log.info("Delay codes loaded: %d codes", len(codes))
        except Exception as e:
            log.error("Failed to load delay codes: %s", e)

    def load_naptan(self) -> None:
        """
        Load NaPTAN data (17 MB for Lancashire).
        Call separately as it's large and not needed for every startup.

        Cached on disk for CACHE_TTL_STATIC (7 days); no network hit on
        subsequent calls within that window.
        """
        try:
            log.info("Loading NaPTAN (Lancashire)...")
            stops = disk_cache_load("naptan", max_age=CACHE_TTL_STATIC)

            if stops is None:
                buf = stream_large_file(NAPTAN_PATH, timeout=HTTP_TIMEOUT_LARGE)
                stops = parse_naptan_xml(buf, filter_region=True)
                disk_cache_save("naptan", stops)

            self.store.set_reference("naptan", stops)
            log.info("NaPTAN loaded: %d stops in region", len(stops))
        except Exception as e:
            log.error("Failed to load NaPTAN: %s", e)

    def load_schedule(self) -> dict:
        """
        Load the daily rail schedule (~122 MB gzipped JSON).
        Call on-demand — this is a heavy operation.

        Cached on disk for CACHE_TTL_STATIC (7 days).  The schedule updates
        each weekday, so pass force=True from a nightly job when needed.
        """
        from live_data.client import fetch_gzipped_json
        from live_data.config import RAIL_SCHEDULE_PATH

        log.info("Loading rail schedule...")
        try:
            data = disk_cache_load("schedule", max_age=CACHE_TTL_STATIC)

            if data is None:
                data = fetch_gzipped_json(RAIL_SCHEDULE_PATH,
                                          timeout=HTTP_TIMEOUT_LARGE)
                disk_cache_save("schedule", data)

            self.store.set_reference("schedule", data)
            log.info("Rail schedule loaded")
            return {"status": "loaded", "type": type(data).__name__}
        except Exception as e:
            log.error("Failed to load schedule: %s", e)
            return {"status": "error", "error": str(e)}

    # -------------------------------------------------------------------
    # Convenience lookups (use CORPUS indices)
    # -------------------------------------------------------------------
    def stanox_to_name(self, stanox: str) -> str:
        """Resolve a STANOX code to a human-readable location name."""
        indices = self.store.get_reference("corpus_indices")
        if indices:
            name = indices.get("stanox_to_name", {}).get(stanox)
            if name:
                return name
        return stanox

    def stanox_to_crs(self, stanox: str) -> str:
        """Resolve a STANOX code to a CRS (3-alpha) code."""
        indices = self.store.get_reference("corpus_indices")
        if indices:
            return indices.get("stanox_to_crs", {}).get(stanox, "")
        return ""

    def crs_to_stanox(self, crs: str) -> str:
        """Resolve a CRS code to a STANOX code."""
        indices = self.store.get_reference("corpus_indices")
        if indices:
            return indices.get("crs_to_stanox", {}).get(crs, "")
        return ""

    # -------------------------------------------------------------------
    # Eviction
    # -------------------------------------------------------------------
    def _eviction_loop(self) -> None:
        """Periodically evict expired cache entries."""
        while not self._stop_event.is_set():
            self._stop_event.wait(timeout=30)
            if self._stop_event.is_set():
                break
            evicted = self.store.evict_expired()
            if evicted > 0:
                log.debug("Evicted %d expired cache entries", evicted)
