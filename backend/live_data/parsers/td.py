"""
Parser for Train Describer (TD) messages — C-class and S-class.

Messages arrive as JSON over STOMP on /topic/TD_ALL_SIG_AREA.
Each frame body is a JSON array containing one or more message objects.

Throughput: typically ~230/min, bursts up to thousands/min.
Region filtering by area_id is critical for performance.
"""

from __future__ import annotations
import json
import logging
from typing import Any, List, Tuple

from live_data.models import (
    TDBerthStep,
    TDBerthCancel,
    TDBerthInterpose,
    TDSignalUpdate,
)
from live_data.config import REGIONAL_TD_AREAS

log = logging.getLogger(__name__)

# C-class message envelope keys → msg_type
_C_CLASS_KEYS = {
    "CA_MSG": "CA",
    "CB_MSG": "CB",
    "CC_MSG": "CC",
    "CT_MSG": "CT",
}

# S-class message envelope keys → msg_type
_S_CLASS_KEYS = {
    "SF_MSG": "SF",
    "SG_MSG": "SG",
    "SH_MSG": "SH",
}


def parse_td_batch(raw_body: str,
                   filter_areas: bool = True) -> List[Tuple[str, Any]]:
    """
    Parse a STOMP TD message frame.

    Args:
        raw_body: The raw STOMP frame body (JSON array)
        filter_areas: If True, discard messages outside REGIONAL_TD_AREAS

    Returns:
        List of (msg_type, parsed_model) tuples.
        CT (heartbeat) messages are skipped.
    """
    try:
        messages = json.loads(raw_body)
    except json.JSONDecodeError as e:
        log.warning("Failed to decode TD batch: %s", e)
        return []

    if not isinstance(messages, list):
        messages = [messages]

    results = []
    for msg in messages:
        parsed = _parse_single(msg, filter_areas)
        if parsed is not None:
            results.append(parsed)

    return results


def _parse_single(msg: dict,
                  filter_areas: bool) -> Tuple[str, Any] | None:
    """Parse a single TD message from its envelope."""

    # C-class messages
    for key, msg_type in _C_CLASS_KEYS.items():
        if key in msg:
            return _parse_c_class(msg_type, msg[key], filter_areas)

    # S-class messages
    for key, msg_type in _S_CLASS_KEYS.items():
        if key in msg:
            return _parse_s_class(msg_type, msg[key], filter_areas)

    return None


def _parse_c_class(msg_type: str, data: dict,
                   filter_areas: bool) -> Tuple[str, Any] | None:
    """Parse a C-class (train movement) TD message."""
    area_id = data.get("area_id", "")

    # Region filter — discard messages from irrelevant signal areas
    if filter_areas and area_id not in REGIONAL_TD_AREAS:
        return None

    timestamp = _safe_int(data.get("time", 0))

    if msg_type == "CA":
        # STEP — train moved from one berth to another
        return ("CA", TDBerthStep(
            area_id=area_id,
            from_berth=data.get("from", ""),
            to_berth=data.get("to", ""),
            descr=data.get("descr", ""),
            timestamp=timestamp,
        ))

    elif msg_type == "CB":
        # CANCEL — berth cleared
        return ("CB", TDBerthCancel(
            area_id=area_id,
            from_berth=data.get("from", ""),
            descr=data.get("descr", ""),
            timestamp=timestamp,
        ))

    elif msg_type == "CC":
        # INTERPOSE — berth overwritten
        return ("CC", TDBerthInterpose(
            area_id=area_id,
            to_berth=data.get("to", ""),
            descr=data.get("descr", ""),
            timestamp=timestamp,
        ))

    elif msg_type == "CT":
        # HEARTBEAT — skip
        return None

    return None


def _parse_s_class(msg_type: str, data: dict,
                   filter_areas: bool) -> Tuple[str, Any] | None:
    """Parse an S-class (signalling state) TD message."""
    area_id = data.get("area_id", "")

    if filter_areas and area_id not in REGIONAL_TD_AREAS:
        return None

    if msg_type in ("SF", "SG", "SH"):
        return (msg_type, TDSignalUpdate(
            area_id=area_id,
            address=data.get("address", ""),
            data=data.get("data", ""),
            timestamp=_safe_int(data.get("time", 0)),
        ))

    return None


def _safe_int(val: Any) -> int:
    try:
        return int(val)
    except (ValueError, TypeError):
        return 0
