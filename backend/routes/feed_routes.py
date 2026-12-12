"""
API routes for monitoring live data feed status.
"""

import json
import threading
import time
from flask import (
    Blueprint, Response, jsonify, current_app, after_this_request,
    stream_with_context,
)
from extensions import limiter
from live_data.config import RAIL_STATIONS

feed_bp = Blueprint('feeds', __name__)


def _manager():
    return current_app.config["FEED_MANAGER"]


@feed_bp.route('/api/feeds/status', methods=['GET'])
@limiter.limit("30 per minute")
def feed_status():
    """Return operational status of all live data feeds."""
    return jsonify(_manager().status())


@feed_bp.route('/api/feeds/bus', methods=['GET'])
@limiter.limit("30 per minute")
def bus_positions_all():
    """Return all current bus positions grouped by operator."""
    @after_this_request
    def _set_cache_headers(response):
        response.headers["Cache-Control"] = "public, max-age=5"
        return response

    store = _manager().store
    positions = store.get_all_bus_positions()
    return jsonify({
        "operators": len(positions),
        "positions": positions,
    })


@feed_bp.route('/api/feeds/trains', methods=['GET'])
@limiter.limit("30 per minute")
def active_trains():
    """Return summary of active trains from TRUST feed."""
    store = _manager().store
    summary = store.summary()
    return jsonify({
        "active_trains": summary["active_trains"],
        "td_areas": summary["td_areas"],
        "td_berths_total": summary["td_berths_total"],
        "stats": summary["stats"],
    })


# The endpoint shape is rebuilt at most once per _VIEW_TTL_S; the HTTP
# Cache-Control header already caps client refresh to ~5s, so a matching
# server-side rebuild cadence keeps work bounded under polling load.
_VIEW_TTL_S = 5.0
_view_cache = {"ts": 0.0, "data": None}
_view_cache_lock = threading.Lock()


def _build_train_positions_view(store) -> list:
    indices = store.get_reference("corpus_indices") or {}
    stanox_to_crs = indices.get("stanox_to_crs", {})
    stanox_to_name = indices.get("stanox_to_name", {})

    results = []
    for t in store.get_all_trains():
        stanox = t.get("loc_stanox", "")
        if not stanox:
            continue
        crs = stanox_to_crs.get(stanox, "")
        station = RAIL_STATIONS.get(crs)
        if not station:
            continue
        status = t.get("status", "running")
        if status == "terminated":
            continue
        results.append({
            "train_id": t.get("train_id", ""),
            "toc_id": t.get("toc_id", ""),
            "status": status,
            "event_type": t.get("event_type", ""),
            "station_crs": crs,
            "station_name": stanox_to_name.get(stanox, stanox),
            "latitude": station["lat"],
            "longitude": station["lon"],
            "variation_mins": t.get("timetable_variation", 0),
            "variation_status": t.get("variation_status", ""),
            "platform": t.get("platform", ""),
            "direction": t.get("direction_ind", ""),
        })
    return results


@feed_bp.route('/api/feeds/trains/positions', methods=['GET'])
@limiter.limit("30 per minute")
def train_positions():
    """Return active trains with resolved lat/lon from STANOX via CORPUS."""
    @after_this_request
    def _set_cache_headers(response):
        response.headers["Cache-Control"] = "public, max-age=5"
        return response

    now = time.monotonic()
    with _view_cache_lock:
        if _view_cache["data"] is None or (now - _view_cache["ts"]) >= _VIEW_TTL_S:
            _view_cache["data"] = _build_train_positions_view(_manager().store)
            _view_cache["ts"] = now
        data = _view_cache["data"]
    return jsonify({"count": len(data), "trains": data})


@feed_bp.route('/api/feeds/road', methods=['GET'])
@limiter.limit("30 per minute")
def road_vms():
    """Return current road VMS messages."""
    data = _manager().store.get_road_vms()
    if data is None:
        return jsonify({"messages": [], "count": 0})
    return jsonify({"messages": data, "count": len(data)})


# --- Server-sent-event stream for live bus positions ---------------------
#
# The bus poller refreshes the store every BUS_LIVE_POLL_INTERVAL seconds
# (see live_data/config.py). SSE lets the live map react the moment a new
# poll lands instead of waiting for the client's 20-second timer. Each
# event payload has the same shape as /api/feeds/bus so the frontend can
# reuse its existing parsing path.
#
# Budget-limited for safety:
#   * ``_SSE_HEARTBEAT_S`` — comment frames keep intermediary proxies from
#     closing an idle connection without requiring any client work.
#   * ``_SSE_MAX_DURATION_S`` — close cleanly after an hour so long-lived
#     tabs can't pin a worker forever, and forwarded proxies can reclaim
#     connections. EventSource will auto-reconnect.
_SSE_POLL_INTERVAL_S = 5
_SSE_HEARTBEAT_S = 15
_SSE_MAX_DURATION_S = 60 * 60


def _bus_stream(store):
    """Generator yielding SSE frames with the current bus position view."""
    started = time.monotonic()
    last_payload: str | None = None
    last_heartbeat = started

    # Prime the connection with the current snapshot so the client doesn't
    # have to wait a full poll interval to see anything.
    positions = store.get_all_bus_positions()
    payload = json.dumps({
        "operators": len(positions),
        "positions": positions,
    })
    last_payload = payload
    yield f"data: {payload}\n\n"

    while True:
        time.sleep(_SSE_POLL_INTERVAL_S)

        now = time.monotonic()
        if now - started > _SSE_MAX_DURATION_S:
            break

        positions = store.get_all_bus_positions()
        payload = json.dumps({
            "operators": len(positions),
            "positions": positions,
        })

        if payload != last_payload:
            last_payload = payload
            yield f"data: {payload}\n\n"
            last_heartbeat = now
        elif now - last_heartbeat > _SSE_HEARTBEAT_S:
            yield ": heartbeat\n\n"
            last_heartbeat = now


@feed_bp.route('/api/feeds/stream/bus', methods=['GET'])
# A long-lived SSE connection is a single HTTP request. The default 100/min
# limit would rate-limit clients who open the stream and then legitimately
# reconnect. Use a generous per-minute budget just for this endpoint so a
# browser can reconnect after a drop without getting 429'd.
@limiter.limit("20 per minute")
def bus_positions_stream():
    """Stream live bus positions as Server-Sent Events."""
    store = _manager().store
    gen = stream_with_context(_bus_stream(store))
    headers = {
        "Content-Type": "text/event-stream",
        # Cache-Control: no-cache prevents proxies from buffering events
        # and delivering them in batches instead of as they happen.
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive",
    }
    return Response(gen, headers=headers)
