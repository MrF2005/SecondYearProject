"""
Polls rail departure boards for regional stations.

Fetches /rail/departures/{CRS} for each station, parses the response,
and updates the data store.
"""

from __future__ import annotations
import logging
import time
from dataclasses import asdict

from live_data.feeds.base import BasePoller
from live_data.client import fetch
from live_data.config import (
    RAIL_DEPARTURES_PATH,
    REGIONAL_CRS_CODES,
    RAIL_DEPARTURES_POLL_INTERVAL,
)
from live_data.parsers.departures import parse_rail_departures
from live_data.store import DataStore

log = logging.getLogger(__name__)


class RailDeparturePoller(BasePoller):
    """
    Polls departure boards for regional CRS stations one-at-a-time.

    Previously fanned out all 21 stations in parallel every 30 seconds,
    which produced a 21-request burst twice a minute and contributed to
    the upstream server rate-limiting our IP. Each tick now fetches a
    single station and advances a cursor, so requests are paced evenly
    at one per interval. With 21 stations at a 15s interval, each
    station refreshes roughly every 5 minutes — acceptable for departure
    boards, where most changes (delays, platform alterations) surface
    from the rail STOMP feed rather than the polled snapshot.
    """

    def __init__(self, store: DataStore):
        # Warm up at 5s spacing (the upstream provider's stated "ideal"
        # 12 req/min rate) for one full pass over every station, then settle
        # to the 15s normal interval. Cold-start time-to-first-complete
        # snapshot drops from 5:15 to 1:45. Runs concurrently with the bus
        # warm-up, so the combined rate briefly peaks at ~24 req/min for the
        # first 30s — a bounded, one-off bootstrap cost.
        super().__init__(
            "rail-departures", RAIL_DEPARTURES_POLL_INTERVAL,
            warmup_interval=5,
            warmup_ticks=len(REGIONAL_CRS_CODES),
        )
        self.store = store
        self._stations = list(REGIONAL_CRS_CODES)
        self._next_idx = 0

    def poll_once(self) -> None:
        if not self._stations:
            return

        crs = self._stations[self._next_idx]
        self._next_idx = (self._next_idx + 1) % len(self._stations)

        start = time.monotonic()
        try:
            count = self._fetch_station(crs)
            elapsed = time.monotonic() - start
            log.debug("Rail poll: %s → %d services (%.1fs)", crs, count, elapsed)
        except Exception as e:
            log.debug("Rail departures fetch failed for %s: %s", crs, e)

    def _fetch_station(self, crs: str) -> int:
        """Fetch and parse departure board for a single station."""
        path = f"{RAIL_DEPARTURES_PATH}/{crs}"
        resp = fetch(path)
        entries = parse_rail_departures(resp.content, crs)

        # Store as serializable dicts
        dep_list = []
        for e in entries:
            dep_list.append({
                "service_id": e.service_id,
                "operator": e.operator,
                "operator_code": e.operator_code,
                "destination": e.destination,
                "scheduled_time": e.scheduled_time,
                "expected_time": e.expected_time,
                "platform": e.platform,
                "status": e.status,
                "delay_mins": e.delay_mins,
                "cancellation_reason": e.cancellation_reason,
                "calling_points": e.calling_points,
            })

        self.store.set_departures(crs, {
            "station_crs": crs,
            "departures": dep_list,
            "fetched_at": int(time.time() * 1000),
        })
        return len(dep_list)
