"""
Lazy loader that builds and caches the combined bus + rail stop graph.

The graph is expensive to build (download ~16 MB bus zips + ~120 MB rail
schedule, parse ~140 TXC files + ~500k CIF JSONL records, ~30–60 s total)
but stable — we disk-cache the serialised adjacency/stop_names for 7 days.
In-process we keep it as a module-level singleton.

Bus and rail are parsed separately (totally different formats) but emit the
same ``(from, to, line, runtime_s, mode)`` edge shape and are merged into
one graph via :func:`build_graph`. Both modes share an ATCO keyspace: rail
stations use NaPTAN-style ``9100{TIPLOC}`` codes so they join seamlessly
with bus stops that already appear in the search layer.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Iterable, List, Optional

from live_data.config import BUS_OPERATORS, CACHE_TTL_STATIC
from live_data.disk_cache import disk_cache_load, disk_cache_save
from live_data.graph import Graph, build_graph
from live_data.parsers.cif_schedule import ParsedCif, parse_cif_stream
from live_data.parsers.transxchange import parse_txc
from live_data.rail_schedule import stream_rail_schedule
from live_data.timetable import stream_all_regional_xmls

log = logging.getLogger(__name__)

# Bumped from v1 (bus-only, 3-tuple edges) to v2 when rail was folded in
# and edges grew a mode column. Old caches are incompatible.
_CACHE_KEY = "route_graph_multimodal_v2"
_graph: Optional[Graph] = None
_lock = threading.Lock()


def _serialise(g: Graph) -> dict:
    """Graph → JSON-serialisable dict."""
    return {
        "adjacency": {
            frm: [list(e) for e in edges]
            for frm, edges in g.adjacency.items()
        },
        "stop_names": g.stop_names,
    }


def _deserialise(data: dict) -> Graph:
    g = Graph()
    g.stop_names = data.get("stop_names", {}) or {}
    adj = data.get("adjacency", {}) or {}
    g.adjacency = {}
    for frm, edges in adj.items():
        normalised = []
        for e in edges:
            # Accept both legacy 3-tuple and new 4-tuple cached forms.
            if len(e) == 4:
                to, line, rt, mode = e
            else:
                to, line, rt = e
                mode = "bus"
            normalised.append((to, line, int(rt), mode))
        g.adjacency[frm] = normalised
    return g


def _parse_bus_docs() -> List:
    """Download and parse every regional TransXChange file."""
    docs = []
    for name, blob in stream_all_regional_xmls(list(BUS_OPERATORS)):
        try:
            doc = parse_txc(blob)
            if doc.edges:
                docs.append(doc)
        except Exception as exc:
            log.warning("TXC %s failed: %s", name, exc)
    return docs


def _parse_rail_doc() -> Optional[ParsedCif]:
    """Stream the CIF rail schedule and parse into one ParsedCif doc."""
    try:
        doc = parse_cif_stream(stream_rail_schedule())
        if not doc.edges:
            log.warning("Rail schedule produced no edges")
            return None
        return doc
    except Exception as exc:
        log.warning("Rail schedule unavailable (%s) — continuing without trains", exc)
        return None


def _build_from_upstream() -> Graph:
    log.info("Building multimodal route graph from upstream feeds…")
    t0 = time.time()

    bus_docs = _parse_bus_docs()
    log.info("Parsed %d bus TXC docs in %.1fs",
             len(bus_docs), time.time() - t0)

    rail_t0 = time.time()
    rail_doc = _parse_rail_doc()
    if rail_doc is not None:
        log.info("Parsed rail schedule in %.1fs: %d edges, %d stations",
                 time.time() - rail_t0, len(rail_doc.edges), len(rail_doc.stops))

    all_docs: Iterable = bus_docs + ([rail_doc] if rail_doc else [])
    g = build_graph(all_docs)
    log.info("Built multimodal graph in %.1fs total", time.time() - t0)
    return g


def get_graph(force_refresh: bool = False) -> Optional[Graph]:
    """
    Return the combined bus+rail stop graph.

    Thread-safe: only one thread will build on a cache miss.
    Returns None if upstream is unreachable and no cache exists.
    """
    global _graph
    if _graph is not None and not force_refresh:
        return _graph

    with _lock:
        if _graph is not None and not force_refresh:
            return _graph

        if not force_refresh:
            cached = disk_cache_load(_CACHE_KEY, max_age=CACHE_TTL_STATIC)
            if cached:
                _graph = _deserialise(cached)
                log.info("Graph loaded from disk cache: %d stops, %d edges",
                         _graph.stop_count, _graph.edge_count)
                return _graph

        try:
            g = _build_from_upstream()
            if g.edge_count == 0:
                log.warning("Upstream returned an empty graph; not caching")
                return None
            disk_cache_save(_CACHE_KEY, _serialise(g))
            _graph = g
            return _graph
        except Exception as exc:
            log.warning("Graph build failed: %s", exc)
            return None
