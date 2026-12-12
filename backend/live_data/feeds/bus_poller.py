"""
Polls live bus position data for all regional operators.

Fetches /bus/live/{NOC} for each operator, parses SIRI-VM XML,
filters to regional bounding box, and updates the data store.
"""

from __future__ import annotations
import logging
import time
from datetime import datetime, timezone

from live_data.feeds.base import BasePoller
from live_data.client import fetch_xml_bytes
from live_data.config import (
    BUS_LIVE_PATH,
    BUS_OPERATORS,
    BUS_LIVE_POLL_INTERVAL,
)
from live_data.parsers.bus import parse_siri_vm
from live_data.store import DataStore

log = logging.getLogger(__name__)


def _format_hhmm(ts_ms) -> str:
    """Format a Unix-ms timestamp as local HH:MM, or '' if missing."""
    if not ts_ms:
        return ""
    try:
        dt = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).astimezone()
        return dt.strftime("%H:%M")
    except (ValueError, OSError, TypeError):
        return ""


# SIRI ProgressStatus -> frontend status vocabulary.
_PROGRESS_STATUS_MAP = {
    "onTime": "on-time",
    "delayed": "delayed",
    "cancelled": "cancelled",
    "noProgress": "no-progress",
    "offRoute": "off-route",
}


def _status_from(progress_status, delay_seconds) -> str:
    """Prefer ProgressStatus from the feed; fall back to delay threshold."""
    if progress_status:
        mapped = _PROGRESS_STATUS_MAP.get(progress_status)
        if mapped:
            return mapped
    return "delayed" if (delay_seconds or 0) > 120 else "on-time"


def _sort_departure_ms(pos: dict) -> int | None:
    """
    Pick the best "when does this bus depart" timestamp for sorting.

    Expected time reflects real-time delay, so it's preferred over aimed.
    Recorded_at is last known position — useful as a fallback so vehicles
    from feeds without stop-level timings still surface in a sensible order.
    """
    return (pos.get("expected_departure_time")
            or pos.get("aimed_departure_time")
            or pos.get("recorded_at"))


def _time_until_label(sort_ms: int, now_ms: int) -> str:
    """
    Render the "time" pill text based on how soon the bus departs.

    - Within 60 s (either side of now): "Due" (matches real bus-stop boards).
    - Within the next hour: "N min".
    - Further out: "HH:MM" — switching away from "N min" past 60 keeps the
      pill narrow enough to fit the card layout.
    """
    delta_s = (sort_ms - now_ms) // 1000
    if delta_s < 60:
        return "Due"
    if delta_s < 60 * 60:
        return f"{delta_s // 60} min"
    return _format_hhmm(sort_ms) or "Due"


class BusLivePoller(BasePoller):
    """
    Polls bus operators one-at-a-time in a round-robin cycle.

    The upstream feed updates at most once per minute per operator, so
    polling all operators in parallel burns quota and triggers the server's
    abuse protection. With N operators and an interval of 60s/N, each
    operator still gets refreshed once per minute but requests are spread
    out evenly — well under the documented 12 req/min cap.
    """

    def __init__(self, store: DataStore):
        # Warm up at 5s spacing (the "ideal" 12 req/min rate the upstream
        # provider calls out as acceptable) for exactly one full pass over
        # every operator, then settle back to the 10s normal interval.
        # Cold-start time-to-first-complete-snapshot drops from 60s to 30s.
        super().__init__(
            "bus-live", BUS_LIVE_POLL_INTERVAL,
            warmup_interval=5,
            warmup_ticks=len(BUS_OPERATORS),
        )
        self.store = store
        self._operators = list(BUS_OPERATORS.keys())
        self._next_idx = 0

    def poll_once(self) -> None:
        if not self._operators:
            return

        noc = self._operators[self._next_idx]
        self._next_idx = (self._next_idx + 1) % len(self._operators)

        start = time.monotonic()
        try:
            count = self._fetch_operator(noc)
            elapsed = time.monotonic() - start
            log.debug("Bus poll: %s → %d vehicles (%.1fs)", noc, count, elapsed)
        except Exception as e:
            log.debug("Bus fetch failed for %s: %s", noc, e)

        # Rebuild the pre-shaped API views each cycle so the headline reflects
        # the latest operator's data without waiting a full round-robin pass.
        self._update_api_views()

    def _update_api_views(self) -> None:
        """
        Pre-compute the two bus-shape lists that the API routes serve.

        Both views are sorted by expected (or aimed) departure time so the
        soonest-departing buses show first. This replaced an older "first-N
        seen in operator-dict order" selection that pinned the same five
        destinations to the card no matter when you looked.

        - headline: top-N in /api/live-tracker shape, with sequential ids
          and deduped by destination so the card shows distinct services.
        - departure_view: capped list in /api/departures shape, no id
          (the route assigns ids at serve time so bus ids interleave with
          train ids).
        """
        HEADLINE_LIMIT = 5
        DEPARTURE_LIMIT = 50
        # Allow buses up to 2 min past aimed departure to still surface —
        # the feed can lag, and users would rather see a just-left bus than
        # a blank card.
        PAST_TOLERANCE_MS = 2 * 60 * 1000

        now_ms = int(time.time() * 1000)

        # Flatten every operator's vehicles, annotated with a sort key.
        flattened: list[tuple[int, dict]] = []
        for positions in self.store.get_all_bus_positions().values():
            for pos in positions:
                sort_ms = _sort_departure_ms(pos)
                if sort_ms is None:
                    continue
                if sort_ms < now_ms - PAST_TOLERANCE_MS:
                    continue
                flattened.append((sort_ms, pos))

        flattened.sort(key=lambda t: t[0])

        headline: list = []
        seen_destinations: set[str] = set()
        departure_view: list = []
        bus_id = 0

        for sort_ms, pos in flattened:
            delay = pos.get("delay_seconds") or 0
            status = _status_from(pos.get("progress_status"), delay)
            destination = pos.get("destination_name") or "Unknown"

            scheduled_hhmm = _format_hhmm(pos.get("aimed_departure_time"))
            expected_hhmm = (
                _format_hhmm(pos.get("expected_departure_time"))
                or _format_hhmm(pos.get("recorded_at"))
            )

            if (len(headline) < HEADLINE_LIMIT
                    and destination not in seen_destinations):
                bus_id += 1
                seen_destinations.add(destination)
                headline.append({
                    "id": bus_id,
                    "destination": destination,
                    "time": _time_until_label(sort_ms, now_ms),
                    "duration": "",
                    "status": status,
                })

            if len(departure_view) < DEPARTURE_LIMIT:
                departure_view.append({
                    "type": "bus",
                    "service": f"Bus {pos.get('published_line_name', '')}",
                    "destination": destination,
                    "scheduled": scheduled_hhmm,
                    "expected": expected_hhmm,
                    "status": status,
                    "platform": None,
                    "duration": "",
                    "delayMins": delay // 60 if delay else 0,
                })

            if (len(headline) >= HEADLINE_LIMIT
                    and len(departure_view) >= DEPARTURE_LIMIT):
                break

        self.store.set_bus_api_views(headline, departure_view)

    def _fetch_operator(self, noc: str) -> int:
        """Fetch and parse bus data for a single operator."""
        path = f"{BUS_LIVE_PATH}/{noc}"
        xml_bytes = fetch_xml_bytes(path)
        positions = parse_siri_vm(xml_bytes, noc)

        # Convert to serializable dicts for the store
        pos_dicts = []
        for p in positions:
            pos_dicts.append({
                "operator_noc": p.operator_noc,
                "operator_name": BUS_OPERATORS.get(p.operator_noc, ""),
                "vehicle_ref": p.vehicle_ref,
                "line_ref": p.line_ref,
                "direction_ref": p.direction_ref,
                "published_line_name": p.published_line_name,
                "destination_name": p.destination_name,
                "origin_name": p.origin_name,
                "latitude": p.latitude,
                "longitude": p.longitude,
                "bearing": p.bearing,
                "recorded_at": p.recorded_at,
                "delay_seconds": p.delay_seconds,
                "occupancy": p.occupancy,
                "progress_status": p.progress_status,
                "aimed_departure_time": p.aimed_departure_time,
                "expected_departure_time": p.expected_departure_time,
            })

        self.store.set_bus_positions(noc, pos_dicts)
        return len(pos_dicts)
