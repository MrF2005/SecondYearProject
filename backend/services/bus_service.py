"""
Bus service — reads live bus data from the TransportFeedManager data store.

The live bus endpoint resolves the requested location to a NaPTAN bus stop,
then returns nearby live vehicles sorted by distance to that stop.
"""

from __future__ import annotations

from datetime import datetime, timezone
from math import asin, cos, radians, sin, sqrt
from typing import Any, Dict, List, Optional, Tuple

from flask import current_app

from services import naptan_service


_LIVE_BUS_RADIUS_METRES = 2500
_LIVE_BUS_FALLBACK_LIMIT = 8


def _store():
    """Get the shared DataStore from the feed manager."""
    return current_app.config["FEED_MANAGER"].store


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _format_hhmm(value: Optional[int]) -> str:
    if not value:
        return datetime.now().strftime("%H:%M")
    return datetime.fromtimestamp(value / 1000).strftime("%H:%M")


def _distance_metres(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371000.0
    d_lat = radians(lat2 - lat1)
    d_lon = radians(lon2 - lon1)
    a = sin(d_lat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(d_lon / 2) ** 2
    return 2 * radius * asin(sqrt(a))


def _rank_stop(stop: dict, query: str) -> Tuple[int, int, str]:
    name = stop.get("common_name", "")
    locality = stop.get("locality", "")
    query_lower = query.lower().strip()
    name_lower = name.lower()
    locality_lower = locality.lower()

    score = 50
    if stop.get("atco_code", "").lower() == query_lower:
        score = 0
    elif query_lower == name_lower:
        score = 1
    elif query_lower in name_lower:
        score = 2
    elif query_lower == locality_lower:
        score = 3
    elif query_lower in locality_lower:
        score = 4

    if "bus station" in name_lower:
        score -= 1

    return score, len(name), name_lower


def _resolve_bus_stop(stop_query: str) -> Optional[dict]:
    query = (stop_query or "").strip()
    if not query:
        return None

    direct = naptan_service.get_stop_by_atco(query)
    if direct and direct.get("stop_type") == "bus":
        return direct

    matches = naptan_service.find_stops(query, stop_type="bus")
    if not matches:
        matches = naptan_service.find_stops("", stop_type="bus", locality=query) or []

    if not matches:
        return None

    return sorted(matches, key=lambda stop: _rank_stop(stop, query))[0]


def _bus_departure_payload(pos: dict, stop: Optional[dict], distance_m: Optional[float]) -> dict:
    delay_seconds = int(pos.get("delay_seconds") or 0)
    delay_mins = int(round(abs(delay_seconds) / 60)) if delay_seconds else 0

    if distance_m is not None and distance_m <= 250:
        status = "approaching"
    elif delay_seconds > 120:
        status = "delayed"
    else:
        status = "on-time"

    recorded_at = pos.get("recorded_at")
    observed_time = _format_hhmm(recorded_at)

    payload = {
        "id": pos.get("vehicle_ref") or f"{pos.get('operator_noc', 'bus')}-{pos.get('line_ref', 'unknown')}",
        "type": "bus",
        "service": pos.get("published_line_name") or pos.get("line_ref") or "Bus",
        "route": pos.get("published_line_name") or pos.get("line_ref") or "",
        "operator": pos.get("operator_name") or pos.get("operator_noc") or "Bus operator",
        "destination": pos.get("destination_name") or "Unknown",
        "scheduled": "Live",
        "expected": observed_time,
        "status": status,
        "platform": None,
        "duration": f"{distance_m / 1000:.1f} km away" if distance_m is not None else "",
        "delayMins": delay_mins,
        "delay_mins": delay_mins,
        "gps_position": {
            "lat": pos.get("latitude"),
            "lon": pos.get("longitude"),
        },
        "occupancy": pos.get("occupancy"),
        "recorded_at": recorded_at,
    }

    if stop:
        payload["stop"] = {
            "atco_code": stop.get("atco_code"),
            "name": stop.get("common_name"),
            "locality": stop.get("locality"),
        }

    if distance_m is not None:
        payload["distance_m"] = int(round(distance_m))

    return payload


def get_live_bus_times(stop_id: str) -> dict:
    """
    Return live bus departures around the requested stop or location.

    The query can be either an ATCO stop code or a bus stop / locality name.
    Results are distance-sorted so the departures board can show the closest
    live services first.
    """
    store = _store()
    all_positions = store.get_all_bus_positions()
    stop = _resolve_bus_stop(stop_id)

    buses: List[Dict[str, Any]] = []

    if stop:
        stop_lat = stop.get("latitude")
        stop_lon = stop.get("longitude")
        # Single pass: compute distance once per bus, then pick within-radius
        # first, falling back to k-nearest if none are inside the radius.
        stop_lat_rad = radians(stop_lat)
        cos_stop_lat = cos(stop_lat_rad)
        radius_m = _LIVE_BUS_RADIUS_METRES
        within: List[Tuple[float, dict]] = []
        all_pairs: List[Tuple[float, dict]] = []

        for noc, positions in all_positions.items():
            for pos in positions:
                lat = pos.get("latitude")
                lon = pos.get("longitude")
                if lat is None or lon is None:
                    continue
                d_lat = radians(lat - stop_lat)
                d_lon = radians(lon - stop_lon)
                a = sin(d_lat / 2) ** 2 + cos_stop_lat * cos(radians(lat)) * sin(d_lon / 2) ** 2
                distance_m = 2 * 6371000.0 * asin(sqrt(a))
                enriched = (distance_m, {"operator_noc": noc, **pos})
                all_pairs.append(enriched)
                if distance_m <= radius_m:
                    within.append(enriched)

        candidates = within if within else all_pairs
        candidates.sort(key=lambda item: item[0])
        for distance_m, pos in candidates[:_LIVE_BUS_FALLBACK_LIMIT]:
            buses.append(_bus_departure_payload(pos, stop, distance_m))
    else:
        for noc, positions in all_positions.items():
            for pos in positions:
                buses.append(_bus_departure_payload({"operator_noc": noc, **pos}, None, None))

        buses = buses[:_LIVE_BUS_FALLBACK_LIMIT]

    return {
        "stop_id": stop_id,
        "stop": {
            "atco_code": stop.get("atco_code"),
            "name": stop.get("common_name"),
            "locality": stop.get("locality"),
            "town": stop.get("town"),
            "latitude": stop.get("latitude"),
            "longitude": stop.get("longitude"),
            "accessibility": stop.get("accessibility", {}),
        } if stop else None,
        "timestamp": _now_iso(),
        "last_updated": _now_iso(),
        "live_data": len(buses) > 0,
        "departures": buses,
        "metadata": {
            "total_buses": len(buses),
            "operators_reporting": len(all_positions),
            "matched_stop": stop.get("common_name") if stop else None,
            "radius_metres": _LIVE_BUS_RADIUS_METRES,
        },
    }
