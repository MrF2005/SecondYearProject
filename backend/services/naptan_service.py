"""
NaPTAN service — looks up bus stops and rail stations.

Primary source: upstream NaPTAN XML from transport.scc.lancs.ac.uk (~17 MB,
~4,500 stops in the Preston–Lancaster region), cached on disk for 7 days.
Falls back to the bundled seed dataset when upstream is unreachable
(offline dev, no campus network).

Search prioritises common_name matches so a query like "lancaster" ranks
"Lancaster Bus Station" above every stop that merely sits in the Lancaster
locality.
"""
from __future__ import annotations

import functools
import logging
from typing import List, Optional

from data.naptan_data import (
    NAPTAN_STOPS as SEED_STOPS,
    get_stop_by_atco as _seed_get_by_atco,
)
from live_data.client import fetch_xml_bytes
from live_data.config import CACHE_TTL_STATIC, NAPTAN_PATH
from live_data.disk_cache import disk_cache_load, disk_cache_save
from live_data.parsers.naptan import parse_naptan_xml

log = logging.getLogger(__name__)

_CACHE_KEY = "naptan_stops_regional"
_stops_cache: Optional[List[dict]] = None
_atco_index: dict[str, dict] = {}
_rail_supplement_applied = False

# NaPTAN StopType codes → our simplified classification.
_BUS_TYPES = {"BCT", "BCS", "BST", "BCQ", "BCE", "BCP"}
_RAIL_TYPES = {"RSE", "RLY", "RPL", "RPLY", "RFH"}


def _classify_stop_type(naptan_type: str) -> str:
    if naptan_type in _BUS_TYPES:
        return "bus"
    if naptan_type in _RAIL_TYPES:
        return "train"
    return "other"


def _normalise_upstream(stop: dict) -> dict:
    """Convert upstream NaPTAN parser output to our API shape."""
    descriptors = []
    indicator = stop.get("indicator")
    landmark = stop.get("landmark")
    if indicator:
        descriptors.append(indicator)
    if landmark and landmark not in descriptors:
        descriptors.append(landmark)

    out = {
        "atco_code": stop.get("atco_code", ""),
        "common_name": stop.get("common_name", ""),
        "street": stop.get("street", ""),
        "locality": stop.get("town") or stop.get("suburb") or "",
        "town": stop.get("town", ""),
        "stop_type": _classify_stop_type(stop.get("stop_type", "")),
        "latitude": stop.get("latitude"),
        "longitude": stop.get("longitude"),
        "descriptors": descriptors,
        # Accessibility flags aren't in NaPTAN — leave null so callers can
        # distinguish "unknown" from "false".
        "accessibility": {"wheelchair": None, "audio": None, "visual": None},
    }
    if stop.get("crs"):
        out["crs"] = stop["crs"]
    return out


def _attach_lc_fields(stop: dict) -> None:
    """Stash lowercase copies so search doesn't re-lowercase per keystroke."""
    name_lc = (stop.get("common_name") or "").lower()
    street_lc = (stop.get("street") or "").lower()
    locality_lc = (stop.get("locality") or "").lower()
    town_lc = (stop.get("town") or "").lower()
    atco_lc = (stop.get("atco_code") or "").lower()
    stop["_lc"] = {
        "name": name_lc,
        "name_words": name_lc.split(),
        "street": street_lc,
        "locality": locality_lc,
        "town": town_lc,
        "atco": atco_lc,
        "haystack": f"{name_lc} {street_lc} {locality_lc} {town_lc}",
    }


def _rebuild_indexes(stops: List[dict]) -> None:
    """Populate _atco_index + per-stop lowercase fields; clear the search cache."""
    _atco_index.clear()
    for s in stops:
        _attach_lc_fields(s)
        atco = (s.get("atco_code") or "").upper()
        if atco:
            _atco_index[atco] = s
    _find_stops_cached.cache_clear()


def _apply_rail_supplement_to(stops: List[dict]) -> int:
    """
    Append rail stations from the routing graph that aren't in NaPTAN.

    The regional NaPTAN only covers the Preston/Lancaster bbox, but the rail
    graph includes intercity destinations. Returns number of stops added.
    """
    try:
        from live_data.graph_loader import get_graph
        g = get_graph()
    except Exception as exc:
        log.debug("Rail supplement skipped (graph unavailable): %s", exc)
        return 0

    if g is None:
        return 0

    have_atcos = {s.get("atco_code", "") for s in stops}
    added = 0
    for atco, name in g.stop_names.items():
        if not atco.startswith("9100"):
            continue
        if atco in have_atcos:
            continue
        stops.append({
            "atco_code": atco,
            "common_name": name,
            "street": "",
            "locality": "",
            "town": "",
            "stop_type": "train",
            "latitude": None,
            "longitude": None,
            "descriptors": ["Railway station"],
            "accessibility": {"wheelchair": None, "audio": None, "visual": None},
        })
        added += 1
    return added


def _load_stops() -> List[dict]:
    """Load stops (upstream → disk cache → seed fallback). Cached in-process."""
    global _stops_cache
    if _stops_cache is not None:
        return _stops_cache

    cached = disk_cache_load(_CACHE_KEY, max_age=CACHE_TTL_STATIC)
    if cached:
        _stops_cache = cached
        _rebuild_indexes(_stops_cache)
        log.info("NaPTAN: loaded %d stops from disk cache", len(cached))
        return _stops_cache

    try:
        log.info("NaPTAN: fetching upstream (~17 MB, one-time)...")
        raw = fetch_xml_bytes(NAPTAN_PATH, timeout=60)
        parsed = parse_naptan_xml(raw, filter_region=True)
        stops = [_normalise_upstream(s) for s in parsed.values()
                 if s.get("common_name")]
        # Supplement BEFORE persisting so the disk cache captures it too.
        added = _apply_rail_supplement_to(stops)
        disk_cache_save(_CACHE_KEY, stops)
        _stops_cache = stops
        _rebuild_indexes(_stops_cache)
        if added:
            log.info("NaPTAN: supplemented with %d rail stations from graph", added)
        log.info("NaPTAN: loaded %d stops from upstream", len(stops))
        return _stops_cache
    except Exception as exc:
        log.warning("NaPTAN upstream unavailable (%s) — using seed data", exc)
        _stops_cache = list(SEED_STOPS)
        _rebuild_indexes(_stops_cache)
        return _stops_cache


def _ensure_rail_supplement() -> None:
    """Idempotent supplement for cold-start paths that didn't supplement pre-save."""
    global _rail_supplement_applied
    if _rail_supplement_applied:
        return

    stops = _load_stops()
    added = _apply_rail_supplement_to(stops)
    if added:
        _rebuild_indexes(stops)
        log.info("NaPTAN: supplemented with %d rail stations from graph", added)
    _rail_supplement_applied = True


def _rank_single(stop: dict, q: str) -> int:
    """Single-token ranker. Lower score = better match. 99 means no match."""
    lc = stop["_lc"]
    name = lc["name"]
    if name.startswith(q):
        return 0
    if any(w.startswith(q) for w in lc["name_words"]):
        return 1
    if q in name:
        return 2
    if q in lc["street"]:
        return 3
    if q in lc["locality"] or q in lc["town"]:
        return 4
    if q in lc["atco"]:
        return 5
    return 99


def _rank_multi(stop: dict, tokens: tuple) -> int:
    """
    Multi-token ranker. Every token must appear somewhere in
    common_name / street / locality / town. Score favours stops where all
    tokens land in common_name — those are the strongest candidates.
    """
    lc = stop["_lc"]
    haystack = lc["haystack"]
    if not all(t in haystack for t in tokens):
        return 99

    name = lc["name"]
    in_name = sum(1 for t in tokens if t in name)
    missing_from_name = len(tokens) - in_name
    first_prefix_bonus = 0 if name.startswith(tokens[0]) else 1
    word_start_bonus = 0 if any(w.startswith(tokens[0]) for w in lc["name_words"]) else 1
    return missing_from_name * 10 + first_prefix_bonus * 2 + word_start_bonus


@functools.lru_cache(maxsize=256)
def _find_stops_cached(q: str, stop_type: Optional[str], locality_key: Optional[str],
                       limit: int) -> tuple:
    tokens = tuple(q.split())
    single = len(tokens) == 1
    scored = []
    for s in _stops_cache or []:
        if stop_type and s.get("stop_type") != stop_type:
            continue
        if locality_key and s["_lc"]["locality"] != locality_key:
            continue
        score = _rank_single(s, q) if single else _rank_multi(s, tokens)
        if score < 99:
            scored.append((score, s["_lc"]["name"], s))
    scored.sort(key=lambda t: (t[0], t[1]))
    return tuple(s for _, _, s in scored[:limit])


def find_stops(query: str, stop_type: Optional[str] = None,
               locality: Optional[str] = None,
               limit: int = 50) -> list:
    """
    Ranked search across all loaded stops. common_name matches rank highest.

    Multi-word queries require every token to appear somewhere in the stop's
    searchable fields (name, street, locality/town), with a strong preference
    for matches that land in common_name.

    Args:
        query:     Search string.
        stop_type: 'bus' or 'train' filter (optional).
        locality:  Exact-match locality filter (optional).
        limit:     Max results to return.

    Returns:
        List of stop dicts, best matches first.
    """
    q = (query or "").lower().strip()
    if not q:
        return []

    _load_stops()
    _ensure_rail_supplement()
    locality_key = locality.lower() if locality else None
    return list(_find_stops_cached(q, stop_type, locality_key, limit))


def get_stop_by_atco(atco_code: str) -> Optional[dict]:
    """Return stop details for an ATCO code, or None."""
    _load_stops()
    hit = _atco_index.get((atco_code or "").upper())
    if hit:
        return hit
    return _seed_get_by_atco(atco_code)


def find_stops_by_locality(locality: str) -> list:
    """All stops in a locality (case-insensitive, matches locality or town)."""
    key = (locality or "").lower()
    if not key:
        return []
    return [s for s in _load_stops()
            if s["_lc"]["locality"] == key or s["_lc"]["town"] == key]


def get_localities() -> list:
    """Sorted list of every locality/town present in the dataset."""
    seen = set()
    for s in _load_stops():
        loc = s.get("locality") or s.get("town")
        if loc:
            seen.add(loc)
    return sorted(seen)
