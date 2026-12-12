"""
Journey planner service — resolves free-text origin/destination queries to
real bus stops / rail stations (via NaPTAN) and plans a route over the
combined TransXChange + CIF stop graph.

The planner picks the best (origin_atco, destination_atco) combination from
the top-N NaPTAN matches on each side, running Dijkstra per pair. This handles
named places with multiple stops (e.g. "Lancaster Bus Station" has several
bays, "Common Garden Street" has two direction stops), plus lets rail
stations that share a NaPTAN locality compete on equal footing with bus
stops when the user just types a place name.

Result shape matches the legacy ``routes.json`` response so the frontend
doesn't need changes — multi-modal journeys show up as mixed ``bus``/``train``
legs inside ``steps`` with the overall ``mode`` field set to ``"mixed"``
when a journey spans both.
"""
from __future__ import annotations

import logging
from typing import List, Optional

from live_data.graph_loader import get_graph
from live_data.graph import Route, route_multi_source
from services import naptan_service
from utils import haversine_m

log = logging.getLogger(__name__)

# When a user types a place name, try up to this many candidate stops per side.
_MAX_CANDIDATES = 5

# Two stops closer than this (straight-line metres) are treated as "the same
# place" — a journey between them is just a short walk, not a bus/train ride.
# 300 m ≈ 3-4 min walk, which covers adjacent bus-station bays, multiple
# entrances of a rail station, and nearby stops that share a common name.
_MIN_JOURNEY_DISTANCE_M = 300

# Per-mode step rendering.
_MODE_ICONS = {"bus": "\U0001F68C", "train": "\U0001F686"}   # 🚌 / 🚆
_MODE_LABELS = {"bus": "Bus", "train": "Train"}

# Fares — rough but realistic for the region.
# Local Stagecoach single is £2.10 per boarding; Northern short-hop rail is
# roughly £5 flat for regional journeys.
_BUS_FARE_PER_LEG = 2.10
_TRAIN_FARE_PER_LEG = 5.00


def plan(origin_query: str, destination_query: str) -> List[dict]:
    """
    Return a list of journey options in the legacy routes.json response shape.

    Each option is one full journey (possibly multi-leg, possibly multi-modal).
    Currently we return at most one option — the fastest — but the shape is a
    list so we can add alternatives later without frontend changes.

    "Same place" queries (e.g. ``Lancaster → Lancaster``) return an empty
    list: identical queries are rejected outright, and candidate pairs whose
    stops sit within :data:`_MIN_JOURNEY_DISTANCE_M` are skipped so the
    router doesn't manufacture a meandering bus loop between neighbouring
    stops that happen to share a name.
    """
    q_origin = (origin_query or "").strip().lower()
    q_dest = (destination_query or "").strip().lower()
    if not q_origin or not q_dest:
        return []
    if q_origin == q_dest:
        return []

    g = get_graph()
    if g is None:
        log.info("Graph unavailable — planner returning empty")
        return []

    origin_stops = naptan_service.find_stops(origin_query, limit=_MAX_CANDIDATES)
    dest_stops = naptan_service.find_stops(destination_query, limit=_MAX_CANDIDATES)
    if not origin_stops or not dest_stops:
        return []

    # Filter candidates whose ATCO isn't in the graph at all — no point
    # seeding Dijkstra from/to them.
    origin_by_atco = {
        o.get("atco_code", ""): o for o in origin_stops
        if o.get("atco_code") and (o["atco_code"] in g.adjacency or o["atco_code"] in g.stop_names)
    }
    dest_by_atco = {
        d.get("atco_code", ""): d for d in dest_stops
        if d.get("atco_code") and (d["atco_code"] in g.adjacency or d["atco_code"] in g.stop_names)
    }
    if not origin_by_atco or not dest_by_atco:
        return []

    # One multi-source Dijkstra replaces the old N×M per-pair loop.
    routes = route_multi_source(g, origin_by_atco.keys(), dest_by_atco.keys())

    best: Optional[Route] = None
    best_origin_name = ""
    best_dest_name = ""
    for d_atco, r in routes.items():
        if not r or r.total_seconds <= 0:
            continue
        o = origin_by_atco.get(r.origin_atco)
        d = dest_by_atco.get(d_atco)
        if o is None or d is None:
            continue
        if o.get("atco_code") == d.get("atco_code"):
            continue
        dist = _distance_m(o, d)
        if dist is not None and dist < _MIN_JOURNEY_DISTANCE_M:
            continue
        if best is None or r.total_seconds < best.total_seconds:
            best = r
            best_origin_name = o.get("common_name", "")
            best_dest_name = d.get("common_name", "")

    if best is None:
        return []

    return [_format_route(best, best_origin_name, best_dest_name)]


def _distance_m(a: dict, b: dict) -> Optional[float]:
    """Haversine distance in metres, or None if either stop lacks coords."""
    lat1 = a.get("latitude")
    lon1 = a.get("longitude")
    lat2 = b.get("latitude")
    lon2 = b.get("longitude")
    if None in (lat1, lon1, lat2, lon2):
        return None
    return haversine_m(lat1, lon1, lat2, lon2)


def _format_route(r: Route, origin_name: str, destination_name: str) -> dict:
    """Convert a Route into the UI-facing shape used by /api/routes."""
    steps = []
    price = 0.0
    modes_seen: set = set()
    for leg in r.legs:
        mode = leg.mode or "bus"
        modes_seen.add(mode)
        icon = _MODE_ICONS.get(mode, _MODE_ICONS["bus"])
        label = _MODE_LABELS.get(mode, "Bus")
        steps.append({
            "mode": mode,
            "icon": icon,
            "name": f"{label} {leg.line}",
            "desc": f"{leg.from_name} → {leg.to_name}",
            "time": _format_mins(leg.seconds // 60),
            "stops": len(leg.stops),
        })
        price += _TRAIN_FARE_PER_LEG if mode == "train" else _BUS_FARE_PER_LEG

    duration_mins = max(1, r.total_minutes)
    if not r.legs:
        price = _BUS_FARE_PER_LEG
        overall_mode = "bus"
    elif len(modes_seen) == 1:
        overall_mode = next(iter(modes_seen))
    else:
        overall_mode = "mixed"

    return {
        "start": origin_name,
        "destination": destination_name,
        "mode": overall_mode,
        "steps": steps,
        "duration": _format_mins(duration_mins),
        "duration_mins": duration_mins,
        "price": round(price, 2),
        "transfers": r.transfers,
        "status": "on-time",
    }


def _format_mins(m: int) -> str:
    if m < 60:
        return f"{m} min"
    h, mm = divmod(m, 60)
    if mm == 0:
        return f"{h}h"
    return f"{h}h {mm}min"
