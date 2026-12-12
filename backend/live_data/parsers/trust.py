"""
Parser for TRUST train movement messages (types 0001-0008).

Messages arrive as JSON batches over STOMP on /topic/TRAIN_MVT_ALL_TOC.
Each STOMP frame body contains a JSON array of message objects.

Throughput: typically ~30/min, bursts up to hundreds/min.
"""

from __future__ import annotations
import json
import logging
from typing import Any, Dict, List, Optional, Tuple

from live_data.models import (
    TrainActivation,
    TrainMovement,
    TrainCancellation,
    TrainReinstatement,
    ChangeOfOrigin,
    ChangeOfIdentity,
    ChangeOfLocation,
)
from live_data.config import REGIONAL_STANOX_PREFIXES

log = logging.getLogger(__name__)

# Message types we handle
_HANDLERS = {}


def _safe_int(val: Any) -> Optional[int]:
    """Convert a string timestamp to int, or None."""
    if val is None or val == "" or val == "null":
        return None
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


def _is_regional_stanox(stanox: str) -> bool:
    """Check if a STANOX code belongs to our regional area."""
    if not stanox or len(stanox) < 2:
        return False
    return stanox[:2] in REGIONAL_STANOX_PREFIXES


def parse_trust_batch(raw_body: str) -> List[Tuple[str, Any]]:
    """
    Parse a STOMP TRUST message frame.

    Args:
        raw_body: The raw STOMP frame body (JSON array)

    Returns:
        List of (msg_type, parsed_model) tuples for messages relevant
        to our region. Non-regional messages are discarded.
    """
    try:
        messages = json.loads(raw_body)
    except json.JSONDecodeError as e:
        log.warning("Failed to decode TRUST batch: %s", e)
        return []

    if not isinstance(messages, list):
        messages = [messages]

    results = []
    for msg in messages:
        header = msg.get("header", {})
        body = msg.get("body", {})
        msg_type = header.get("msg_type", "")

        parsed = _parse_single(msg_type, body)
        if parsed is not None:
            results.append((msg_type, parsed))

    return results


def _parse_single(msg_type: str, body: dict) -> Any:
    """Parse a single TRUST message, returning None if not relevant."""
    handler = _HANDLERS.get(msg_type)
    if handler is None:
        return None
    return handler(body)


# ---------------------------------------------------------------------------
# 0001 — Train Activation
# ---------------------------------------------------------------------------
def _parse_activation(body: dict) -> Optional[TrainActivation]:
    stanox = body.get("sched_origin_stanox", "")
    tp_stanox = body.get("tp_origin_stanox", "")
    # Filter: only trains originating in or passing through our region
    if not (_is_regional_stanox(stanox) or _is_regional_stanox(tp_stanox)):
        return None

    return TrainActivation(
        msg_type="0001",
        train_id=body.get("train_id", ""),
        train_uid=body.get("train_uid", ""),
        train_service_code=body.get("train_service_code", ""),
        toc_id=body.get("toc_id", ""),
        schedule_source=body.get("schedule_source", ""),
        schedule_type=body.get("schedule_type", ""),
        sched_origin_stanox=stanox,
        origin_dep_timestamp=_safe_int(body.get("origin_dep_timestamp")),
        tp_origin_timestamp=body.get("tp_origin_timestamp"),
        schedule_wtt_id=body.get("schedule_wtt_id"),
        creation_timestamp=_safe_int(body.get("creation_timestamp")),
    )

_HANDLERS["0001"] = _parse_activation


# ---------------------------------------------------------------------------
# 0002 — Train Cancellation
# ---------------------------------------------------------------------------
def _parse_cancellation(body: dict) -> Optional[TrainCancellation]:
    stanox = body.get("loc_stanox", "")
    if not _is_regional_stanox(stanox):
        return None

    return TrainCancellation(
        msg_type="0002",
        train_id=body.get("train_id", ""),
        train_service_code=body.get("train_service_code", ""),
        toc_id=body.get("toc_id", ""),
        loc_stanox=stanox,
        canx_type=body.get("canx_type", ""),
        canx_reason_code=body.get("canx_reason_code", ""),
        canx_timestamp=_safe_int(body.get("canx_timestamp")),
        dep_timestamp=_safe_int(body.get("dep_timestamp")),
    )

_HANDLERS["0002"] = _parse_cancellation


# ---------------------------------------------------------------------------
# 0003 — Train Movement
# ---------------------------------------------------------------------------
def _parse_movement(body: dict) -> Optional[TrainMovement]:
    stanox = body.get("loc_stanox", "")
    if not _is_regional_stanox(stanox):
        return None

    return TrainMovement(
        msg_type="0003",
        train_id=body.get("train_id", ""),
        train_service_code=body.get("train_service_code", ""),
        toc_id=body.get("toc_id", ""),
        event_type=body.get("event_type", ""),
        planned_event_type=body.get("planned_event_type", ""),
        loc_stanox=stanox,
        actual_timestamp=_safe_int(body.get("actual_timestamp")),
        planned_timestamp=_safe_int(body.get("planned_timestamp")),
        gbtt_timestamp=_safe_int(body.get("gbtt_timestamp")),
        timetable_variation=int(body.get("timetable_variation", 0) or 0),
        variation_status=body.get("variation_status", ""),
        platform=body.get("platform", "").strip(),
        direction_ind=body.get("direction_ind", ""),
        train_terminated=body.get("train_terminated", "false"),
        delay_monitoring_point=body.get("delay_monitoring_point", "false"),
        offroute_ind=body.get("offroute_ind", "false"),
        next_report_stanox=body.get("next_report_stanox", ""),
        next_report_run_time=body.get("next_report_run_time", ""),
        correction_ind=body.get("correction_ind", "false"),
        event_source=body.get("event_source", ""),
    )

_HANDLERS["0003"] = _parse_movement


# ---------------------------------------------------------------------------
# 0005 — Train Reinstatement
# ---------------------------------------------------------------------------
def _parse_reinstatement(body: dict) -> Optional[TrainReinstatement]:
    stanox = body.get("loc_stanox", "")
    if not _is_regional_stanox(stanox):
        return None

    return TrainReinstatement(
        msg_type="0005",
        train_id=body.get("train_id", ""),
        train_service_code=body.get("train_service_code", ""),
        toc_id=body.get("toc_id", ""),
        loc_stanox=stanox,
        dep_timestamp=_safe_int(body.get("dep_timestamp")),
        reinstatement_timestamp=_safe_int(body.get("reinstatement_timestamp")),
    )

_HANDLERS["0005"] = _parse_reinstatement


# ---------------------------------------------------------------------------
# 0006 — Change of Origin
# ---------------------------------------------------------------------------
def _parse_change_of_origin(body: dict) -> Optional[ChangeOfOrigin]:
    stanox = body.get("loc_stanox", "")
    if not _is_regional_stanox(stanox):
        return None

    return ChangeOfOrigin(
        msg_type="0006",
        train_id=body.get("train_id", ""),
        train_service_code=body.get("train_service_code", ""),
        toc_id=body.get("toc_id", ""),
        loc_stanox=stanox,
        reason_code=body.get("reason_code", ""),
        dep_timestamp=_safe_int(body.get("dep_timestamp")),
        coo_timestamp=_safe_int(body.get("coo_timestamp")),
    )

_HANDLERS["0006"] = _parse_change_of_origin


# ---------------------------------------------------------------------------
# 0007 — Change of Identity (train resigned under a different ID)
# ---------------------------------------------------------------------------
def _parse_change_of_identity(body: dict) -> Optional[ChangeOfIdentity]:
    # 0007 carries no stanox — drop the region filter so we still track any
    # regional train that gets re-identified mid-journey. Cheap: the update
    # only goes through if the original train_id is already in the store.
    return ChangeOfIdentity(
        msg_type="0007",
        train_id=body.get("train_id", ""),
        revised_train_id=body.get("revised_train_id", ""),
        train_service_code=body.get("train_service_code", ""),
        toc_id=body.get("toc_id", ""),
        event_timestamp=_safe_int(body.get("event_timestamp")),
    )

_HANDLERS["0007"] = _parse_change_of_identity


# ---------------------------------------------------------------------------
# 0008 — Change of Location (train jumps stanox without emitting a movement)
# ---------------------------------------------------------------------------
def _parse_change_of_location(body: dict) -> Optional[ChangeOfLocation]:
    stanox = body.get("loc_stanox", "")
    original = body.get("original_loc_stanox", "")
    # Keep the message if either the new or the original location is regional.
    if not (_is_regional_stanox(stanox) or _is_regional_stanox(original)):
        return None

    return ChangeOfLocation(
        msg_type="0008",
        train_id=body.get("train_id", ""),
        train_service_code=body.get("train_service_code", ""),
        toc_id=body.get("toc_id", ""),
        loc_stanox=stanox,
        original_loc_stanox=original,
        dep_timestamp=_safe_int(body.get("dep_timestamp")),
        original_loc_timestamp=_safe_int(body.get("original_loc_timestamp")),
        event_timestamp=_safe_int(body.get("event_timestamp")),
    )

_HANDLERS["0008"] = _parse_change_of_location
