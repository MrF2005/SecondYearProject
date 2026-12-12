"""
Polls weather data for key locations in the region.

Uses /weather?lat=X&lon=Y with a set of representative coordinates.
The server bins locations into areas to manage API rate limits.

Rather than fetching all 6 locations every 5 minutes, we fetch 3 anchor
points that capture the distinct micro-climates in the region:

  - Lancaster  (northern inland)
  - Preston    (southern inland)
  - Blackpool  (western coast)

The remaining 3 locations are within ~10 km of one of these anchors and
share effectively the same weather, so they are derived from the nearest
anchor rather than fetched separately.  This halves the number of API
calls while keeping all 6 store keys populated for existing consumers.

The 3 anchor fetches are submitted to a ThreadPoolExecutor so their
HTTP round-trips overlap; poll latency is bounded by the slowest
request instead of the sum of all three.

Derivation map:
  Morecambe  → Lancaster  (5 km west, same coastal plain)
  Fleetwood  → Blackpool  (10 km north along the same shoreline)
  Kirkham    → Preston    (12 km west, same inland weather cell)
"""

from __future__ import annotations
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict

from live_data.feeds.base import BasePoller
from live_data.client import fetch_json
from live_data.config import WEATHER_PATH, WEATHER_POLL_INTERVAL
from live_data.parsers.weather import parse_weather
from live_data.store import DataStore

log = logging.getLogger(__name__)

# Anchor points — these are actually fetched from the API.
_ANCHORS = [
    (54.05, -2.80, "Lancaster"),
    (53.76, -2.70, "Preston"),
    (53.82, -3.05, "Blackpool"),
]

# Derived locations: (lat, lon, name, anchor_name)
# These are written to the store using the nearest anchor's data.
_DERIVED = [
    (54.07, -2.87, "Morecambe",  "Lancaster"),
    (53.84, -2.99, "Fleetwood",  "Blackpool"),
    (53.84, -2.84, "Kirkham",    "Preston"),
]

# Build a quick lookup: anchor name → (lat, lon)
_ANCHOR_COORDS: dict[str, tuple[float, float]] = {
    name: (lat, lon) for lat, lon, name in _ANCHORS
}


class WeatherPoller(BasePoller):
    """Polls weather for 3 anchor locations; derives 3 nearby locations."""

    def __init__(self, store: DataStore):
        super().__init__("weather", WEATHER_POLL_INTERVAL)
        self.store = store

    def poll_once(self) -> None:
        start = time.monotonic()
        fetched: dict[str, dict] = {}   # anchor name → store dict

        def _fetch_anchor(lat: float, lon: float, name: str):
            """Fetch + parse a single anchor. Returns (lat, lon, name, entry) or None."""
            try:
                data = fetch_json(WEATHER_PATH, params={"lat": lat, "lon": lon})
                parsed = parse_weather(data, lat, lon)
                if parsed:
                    return lat, lon, name, {"name": name, **asdict(parsed)}
            except Exception as e:
                log.debug("Weather fetch failed for %s: %s", name, e)
            return None

        # --- Fetch the 3 anchor points concurrently ---
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda a: _fetch_anchor(*a), _ANCHORS))

        for result in results:
            if result is None:
                continue
            lat, lon, name, entry = result
            self.store.set_weather(lat, lon, entry)
            fetched[name] = entry

        # --- Derive the remaining 3 locations from their nearest anchor ---
        for lat, lon, name, anchor_name in _DERIVED:
            if anchor_name not in fetched:
                # Anchor itself failed — skip the derived location too.
                continue
            try:
                # Shallow spread — the anchor entry is a flat dict of
                # primitives, so no deep copy is needed to isolate the
                # derived entry from the anchor.
                derived = {
                    **fetched[anchor_name],
                    "name": name,
                    "derived_from": anchor_name,
                }
                self.store.set_weather(lat, lon, derived)
            except Exception as e:
                log.debug("Weather derivation failed for %s: %s", name, e)

        elapsed = time.monotonic() - start
        log.debug(
            "Weather poll: %d anchors fetched, %d derived (%.1fs)",
            len(fetched),
            sum(1 for _, _, _, a in _DERIVED if a in fetched),
            elapsed,
        )
