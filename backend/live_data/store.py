"""
Thread-safe in-memory data store with tiered TTL eviction.

Organized by data category. Designed for high write throughput from STOMP
feeds (thousands of messages/minute) with concurrent reads from API handlers.
"""

from __future__ import annotations
import threading
import time
from collections import defaultdict
from typing import Any, Dict, List, Optional

from live_data.config import (
    CACHE_TTL_REALTIME,
    CACHE_TTL_DEPARTURES,
    CACHE_TTL_TRAIN_STATE,
    CACHE_TTL_ROAD_VMS,
    CACHE_TTL_WEATHER,
    CACHE_TTL_REFERENCE,
    CACHE_TTL_STATIC,
)


class _TTLEntry:
    """Wraps a value with an expiry timestamp."""
    __slots__ = ("value", "expires_at")

    def __init__(self, value: Any, ttl: float):
        self.value = value
        self.expires_at = time.monotonic() + ttl

    @property
    def expired(self) -> bool:
        return time.monotonic() >= self.expires_at


class DataStore:
    """
    Central in-memory store for all live transport data.

    Uses fine-grained locks per data section to minimise contention between
    the STOMP listener thread, HTTP pollers, and Flask request threads.
    """

    def __init__(self):
        # --- Real-time bus positions (keyed by operator NOC) ---
        self._bus_positions: Dict[str, _TTLEntry] = {}
        self._bus_lock = threading.Lock()

        # --- Pre-shaped API views computed by the bus poller so that
        #     /api/live-tracker and /api/departures don't reshape the
        #     per-operator dict on every request.
        self._bus_headline: list = []  # /api/live-tracker bus portion
        self._bus_departure_view: list = []  # /api/departures bus portion
        self._bus_api_lock = threading.Lock()

        # --- Train state (keyed by train_id) ---
        self._train_state: Dict[str, _TTLEntry] = {}
        self._train_lock = threading.Lock()

        # --- Train Describer berths: area_id -> berth_id -> (ts_monotonic, headcode)
        # Timestamp lets evict_expired drop stale entries instead of letting
        # the dict grow unboundedly over a long process lifetime.
        self._td_berths: Dict[str, Dict[str, tuple]] = defaultdict(dict)
        self._td_lock = threading.Lock()

        # --- Train Describer S-class signalling state:
        # area_id -> address -> (ts_monotonic, hex_data, msg_type)
        self._td_signals: Dict[str, Dict[str, tuple]] = defaultdict(dict)
        self._td_sig_lock = threading.Lock()

        # --- Departure boards (keyed by CRS code) ---
        self._departures: Dict[str, _TTLEntry] = {}
        self._dep_lock = threading.Lock()

        # --- Weather (keyed by "lat,lon" rounded to 2dp) ---
        self._weather: Dict[str, _TTLEntry] = {}
        self._weather_lock = threading.Lock()

        # --- Road VMS ---
        self._road_vms: Optional[_TTLEntry] = None
        self._road_lock = threading.Lock()

        # --- Reference data (long-lived, keyed by name) ---
        self._reference: Dict[str, Any] = {}
        self._ref_lock = threading.Lock()

        # --- VSTP schedule updates (keyed by train_uid) ---
        self._vstp: Dict[str, Any] = {}
        self._vstp_lock = threading.Lock()

        # --- TSR (Temporary Speed Restrictions) ---
        self._tsr: List[Any] = []
        self._tsr_lock = threading.Lock()

        # --- Stats ---
        self._stats_lock = threading.Lock()
        self._stats = defaultdict(int)

    # -----------------------------------------------------------------------
    # Bus positions
    # -----------------------------------------------------------------------
    def set_bus_positions(self, noc: str, positions: list) -> None:
        with self._bus_lock:
            self._bus_positions[noc] = _TTLEntry(positions, CACHE_TTL_REALTIME)
        self._inc("bus_updates")

    def get_bus_positions(self, noc: str) -> Optional[list]:
        with self._bus_lock:
            entry = self._bus_positions.get(noc)
            if entry and not entry.expired:
                return entry.value
        return None

    def get_all_bus_positions(self) -> Dict[str, list]:
        result = {}
        with self._bus_lock:
            for noc, entry in self._bus_positions.items():
                if not entry.expired:
                    result[noc] = entry.value
        return result

    # --- Pre-shaped API views (updated once per poll, not per request) ---
    def set_bus_api_views(self, headline: list, departure_view: list) -> None:
        """Store the pre-computed API-shape bus lists. Called by the poller."""
        with self._bus_api_lock:
            self._bus_headline = list(headline)
            self._bus_departure_view = list(departure_view)

    def get_bus_headline(self) -> list:
        """Return a shallow copy of the live-tracker-shape bus list."""
        with self._bus_api_lock:
            return list(self._bus_headline)

    def get_bus_departure_view(self) -> list:
        """Return a shallow copy of the departures-shape bus list."""
        with self._bus_api_lock:
            return list(self._bus_departure_view)

    # -----------------------------------------------------------------------
    # Train state (TRUST messages merged per train_id)
    # -----------------------------------------------------------------------
    def update_train(self, train_id: str, data: dict) -> None:
        with self._train_lock:
            entry = self._train_state.get(train_id)
            if entry and not entry.expired:
                entry.value.update(data)
                entry.expires_at = time.monotonic() + CACHE_TTL_TRAIN_STATE
            else:
                self._train_state[train_id] = _TTLEntry(
                    data, CACHE_TTL_TRAIN_STATE
                )
        self._inc("trust_updates")

    def get_train(self, train_id: str) -> Optional[dict]:
        with self._train_lock:
            entry = self._train_state.get(train_id)
            if entry and not entry.expired:
                return entry.value
        return None

    def get_all_trains(self) -> List[dict]:
        results = []
        with self._train_lock:
            for entry in self._train_state.values():
                if not entry.expired:
                    results.append(entry.value)
        return results

    def get_trains_at_stanox(self, stanox: str) -> List[dict]:
        results = []
        with self._train_lock:
            for entry in self._train_state.values():
                if not entry.expired and entry.value.get("loc_stanox") == stanox:
                    results.append(entry.value)
        return results

    def rename_train(self, old_id: str, new_id: str, data: dict) -> None:
        """
        Re-key a train's state when TRUST 0007 renames it.

        Merges the incoming data onto any existing record, then stores it
        under ``new_id``. The old key is removed so future TRUST movements
        under the revised id land on the same record.
        """
        if not new_id or old_id == new_id:
            # Nothing to re-key — fall back to a plain update so the
            # revised_train_id field still gets recorded.
            self.update_train(old_id or new_id, data)
            return

        with self._train_lock:
            old_entry = self._train_state.pop(old_id, None)
            merged = dict(old_entry.value) if old_entry and not old_entry.expired else {}
            merged.update(data)
            self._train_state[new_id] = _TTLEntry(merged, CACHE_TTL_TRAIN_STATE)
        self._inc("trust_updates")

    # -----------------------------------------------------------------------
    # Train Describer berths
    # -----------------------------------------------------------------------
    def td_step(self, area_id: str, from_berth: str, to_berth: str,
                descr: str) -> None:
        now = time.monotonic()
        with self._td_lock:
            area = self._td_berths[area_id]
            area.pop(from_berth, None)
            area[to_berth] = (now, descr)
        self._inc("td_updates")

    def td_cancel(self, area_id: str, from_berth: str) -> None:
        with self._td_lock:
            self._td_berths[area_id].pop(from_berth, None)
        self._inc("td_updates")

    def td_interpose(self, area_id: str, to_berth: str, descr: str) -> None:
        now = time.monotonic()
        with self._td_lock:
            self._td_berths[area_id][to_berth] = (now, descr)
        self._inc("td_updates")

    def get_td_area(self, area_id: str) -> Dict[str, str]:
        with self._td_lock:
            return {b: v[1] for b, v in self._td_berths.get(area_id, {}).items()}

    def get_td_all(self) -> Dict[str, Dict[str, str]]:
        with self._td_lock:
            return {k: {b: v[1] for b, v in area.items()}
                    for k, area in self._td_berths.items()}

    # -----------------------------------------------------------------------
    # Train Describer S-class signalling state (SF/SG/SH)
    # -----------------------------------------------------------------------
    def sig_update(self, area_id: str, address: str, data: str,
                   msg_type: str = "SF") -> None:
        """Record a TD S-class signal/point/track-circuit update."""
        if not area_id or not address:
            return
        now = time.monotonic()
        with self._td_sig_lock:
            self._td_signals[area_id][address] = (now, data, msg_type)
        self._inc("td_sig_updates")

    def get_signals(self, area_id: str) -> Dict[str, dict]:
        """Return {address: {data, msg_type, age_s}} for one TD area."""
        now = time.monotonic()
        with self._td_sig_lock:
            area = self._td_signals.get(area_id, {})
            return {
                addr: {
                    "data": data,
                    "msg_type": msg_type,
                    "age_s": int(now - ts),
                }
                for addr, (ts, data, msg_type) in area.items()
            }

    def get_signals_all(self) -> Dict[str, Dict[str, dict]]:
        now = time.monotonic()
        with self._td_sig_lock:
            return {
                area_id: {
                    addr: {
                        "data": data,
                        "msg_type": msg_type,
                        "age_s": int(now - ts),
                    }
                    for addr, (ts, data, msg_type) in area.items()
                }
                for area_id, area in self._td_signals.items()
            }

    # -----------------------------------------------------------------------
    # Departure boards
    # -----------------------------------------------------------------------
    def set_departures(self, crs: str, data: Any) -> None:
        with self._dep_lock:
            self._departures[crs] = _TTLEntry(data, CACHE_TTL_DEPARTURES)

    def get_departures(self, crs: str) -> Optional[Any]:
        with self._dep_lock:
            entry = self._departures.get(crs)
            if entry and not entry.expired:
                return entry.value
        return None

    # -----------------------------------------------------------------------
    # Weather
    # -----------------------------------------------------------------------
    def set_weather(self, lat: float, lon: float, data: Any) -> None:
        key = f"{lat:.2f},{lon:.2f}"
        with self._weather_lock:
            self._weather[key] = _TTLEntry(data, CACHE_TTL_WEATHER)

    def get_weather(self, lat: float, lon: float) -> Optional[Any]:
        key = f"{lat:.2f},{lon:.2f}"
        with self._weather_lock:
            entry = self._weather.get(key)
            if entry and not entry.expired:
                return entry.value
        return None

    # -----------------------------------------------------------------------
    # Road VMS
    # -----------------------------------------------------------------------
    def set_road_vms(self, data: Any) -> None:
        with self._road_lock:
            self._road_vms = _TTLEntry(data, CACHE_TTL_ROAD_VMS)

    def get_road_vms(self) -> Optional[Any]:
        with self._road_lock:
            if self._road_vms and not self._road_vms.expired:
                return self._road_vms.value
        return None

    # -----------------------------------------------------------------------
    # Reference data (CORPUS, SMART, delay codes, NaPTAN, BPLAN, schedule)
    # -----------------------------------------------------------------------
    def set_reference(self, name: str, data: Any) -> None:
        with self._ref_lock:
            self._reference[name] = data

    def get_reference(self, name: str) -> Optional[Any]:
        with self._ref_lock:
            return self._reference.get(name)

    # -----------------------------------------------------------------------
    # VSTP (Very Short-Term Planning updates)
    # -----------------------------------------------------------------------
    def set_vstp(self, train_uid: str, data: Any) -> None:
        with self._vstp_lock:
            self._vstp[train_uid] = data
        self._inc("vstp_updates")

    def get_vstp(self, train_uid: str) -> Optional[Any]:
        with self._vstp_lock:
            return self._vstp.get(train_uid)

    # -----------------------------------------------------------------------
    # TSR (Temporary Speed Restrictions)
    # -----------------------------------------------------------------------
    def set_tsr(self, data: list) -> None:
        with self._tsr_lock:
            self._tsr = data
        self._inc("tsr_updates")

    def get_tsr(self) -> list:
        with self._tsr_lock:
            return list(self._tsr)

    # -----------------------------------------------------------------------
    # Eviction — call periodically from manager
    # -----------------------------------------------------------------------
    # Train Describer berths older than this are evicted in evict_expired.
    _TD_BERTH_TTL_S = 2 * 3600

    def evict_expired(self) -> int:
        """Remove expired entries. Returns count of evicted items."""
        count = 0
        for store, lock in [
            (self._bus_positions, self._bus_lock),
            (self._train_state, self._train_lock),
            (self._departures, self._dep_lock),
            (self._weather, self._weather_lock),
        ]:
            with lock:
                expired_keys = [k for k, v in store.items() if v.expired]
                for k in expired_keys:
                    del store[k]
                count += len(expired_keys)

        ttl = self._TD_BERTH_TTL_S
        cutoff = time.monotonic() - ttl
        with self._td_lock:
            for area_id, area in list(self._td_berths.items()):
                stale = [b for b, v in area.items() if v[0] < cutoff]
                for b in stale:
                    del area[b]
                if not area:
                    del self._td_berths[area_id]
                count += len(stale)

        with self._td_sig_lock:
            for area_id, area in list(self._td_signals.items()):
                stale = [addr for addr, v in area.items() if v[0] < cutoff]
                for addr in stale:
                    del area[addr]
                if not area:
                    del self._td_signals[area_id]
                count += len(stale)
        return count

    # -----------------------------------------------------------------------
    # Stats
    # -----------------------------------------------------------------------
    def _inc(self, key: str) -> None:
        with self._stats_lock:
            self._stats[key] += 1

    def get_stats(self) -> dict:
        with self._stats_lock:
            return dict(self._stats)

    def summary(self) -> dict:
        """Current store sizes for monitoring."""
        # Each sum() below iterates a nested dict concurrently mutated by
        # the STOMP receiver thread, so take the matching lock to avoid
        # "dictionary changed size during iteration" errors.
        with self._td_lock:
            td_areas = len(self._td_berths)
            td_berths_total = sum(len(v) for v in self._td_berths.values())
        with self._td_sig_lock:
            td_sig_areas = len(self._td_signals)
            td_sig_addresses_total = sum(
                len(v) for v in self._td_signals.values()
            )
        with self._bus_lock:
            bus_operators = len(self._bus_positions)
        with self._train_lock:
            active_trains = len(self._train_state)
        with self._dep_lock:
            departure_boards = len(self._departures)
        with self._weather_lock:
            weather_entries = len(self._weather)
        with self._ref_lock:
            reference_datasets = len(self._reference)
        with self._vstp_lock:
            vstp_entries = len(self._vstp)
        with self._tsr_lock:
            tsr_entries = len(self._tsr)
        return {
            "bus_operators": bus_operators,
            "active_trains": active_trains,
            "td_areas": td_areas,
            "td_berths_total": td_berths_total,
            "td_sig_areas": td_sig_areas,
            "td_sig_addresses_total": td_sig_addresses_total,
            "departure_boards": departure_boards,
            "weather_entries": weather_entries,
            "reference_datasets": reference_datasets,
            "vstp_entries": vstp_entries,
            "tsr_entries": tsr_entries,
            "stats": self.get_stats(),
        }
