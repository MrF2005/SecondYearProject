"""
Rail service — reads live rail data from the TransportFeedManager data store.

Departure boards come from the HTTP poller (rail_poller).
Live train state comes from the STOMP listener (TRUST + TD feeds).
"""

from datetime import datetime
from typing import Dict, List, Optional

from flask import current_app


def _manager():
    return current_app.config["FEED_MANAGER"]


def _store():
    return _manager().store


def get_departures(station_crs: str) -> dict:
    """
    Return rail departures for a given CRS station code.

    Data is populated by the RailDeparturePoller polling
    /rail/departures/{CRS} every 30 seconds.
    """
    store = _store()
    data = store.get_departures(station_crs)

    if data:
        return {
            "station": {"crs": station_crs},
            "timestamp": datetime.now().isoformat(),
            "departures": data.get("departures", []),
            "fetched_at": data.get("fetched_at"),
            "metadata": {
                "total_services": len(data.get("departures", [])),
                "data_source": "transport.scc.lancs.ac.uk",
                "live_data": True,
            },
        }

    # No data yet — feed manager may still be starting or server unreachable
    return {
        "station": {"crs": station_crs},
        "timestamp": datetime.now().isoformat(),
        "departures": [],
        "metadata": {
            "total_services": 0,
            "data_source": "transport.scc.lancs.ac.uk",
            "live_data": False,
            "note": "No departure data available — feed may still be loading",
        },
    }


def connect_stomp_feed() -> dict:
    """Return real STOMP connection status from the feed manager."""
    manager = _manager()
    status = manager.status()
    stomp_info = status.get("feeds", {}).get("stomp", {})

    return {
        "status": "connected" if stomp_info.get("connected") else "disconnected",
        "transport": "STOMP",
        "broker": "transport.scc.lancs.ac.uk",
        "port": 61613,
        "topics": [
            "/topic/TRAIN_MVT_ALL_TOC",
            "/topic/TD_ALL_SIG_AREA",
            "/topic/VSTP_ALL",
            "/topic/TSR_ALL_ROUTE",
        ],
        "messages_processed": stomp_info.get("messages_processed", 0),
        "errors": stomp_info.get("errors", 0),
        "manager_started": status.get("started", False),
    }


def get_live_train_status(service_id: str) -> Optional[dict]:
    """
    Get live status of a specific train by its train_id.

    Looks up TRUST movement data from the data store.
    """
    store = _store()
    train = store.get_train(service_id)

    if train:
        # Resolve STANOX to readable name
        manager = _manager()
        loc_stanox = train.get("loc_stanox", "")
        location_name = manager.stanox_to_name(loc_stanox)

        return {
            "service_id": service_id,
            "timestamp": datetime.now().isoformat(),
            "train_id": train.get("train_id"),
            "status": train.get("status", "unknown"),
            "toc_id": train.get("toc_id"),
            "event_type": train.get("event_type"),
            "location": {
                "stanox": loc_stanox,
                "name": location_name,
                "crs": manager.stanox_to_crs(loc_stanox),
            },
            "timing": {
                "planned": train.get("planned_timestamp"),
                "actual": train.get("actual_timestamp"),
                "variation_mins": train.get("timetable_variation"),
                "variation_status": train.get("variation_status"),
            },
            "platform": train.get("platform"),
            "direction": train.get("direction_ind"),
            "terminated": train.get("train_terminated") == "true",
            "live_data": True,
        }

    return {
        "service_id": service_id,
        "timestamp": datetime.now().isoformat(),
        "status": "not_found",
        "live_data": False,
        "note": "Train not found in TRUST feed — may not be active or outside region",
    }


def get_reliability(station_crs: str) -> dict:
    """
    Return on-time / average delay history for a station from the rolling
    7-day movement log. Empty ``by_hour`` when we haven't observed any
    movements for that CRS yet (cold start or station outside the region).
    """
    manager = _manager()
    history = getattr(manager, "history", None)
    if history is None:
        raise NotImplementedError("history store not attached")

    data = history.reliability_for_crs(station_crs)
    data["generated_at"] = datetime.now().isoformat()
    data["station"] = {"crs": station_crs}
    return data
