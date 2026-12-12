# AI-assisted: Claude Sonnet 4.6, 2026-04-20
"""
Tests for the TRUST batch parser.

Covers the full 0001-0008 message family (except 0004 which Network Rail
deprecated in 2016 and the feed never publishes). Each test constructs a
STOMP-shaped JSON body and asserts the parser either returns a populated
dataclass or drops the message via the regional-stanox filter.
"""
from __future__ import annotations

import json

from live_data.models import (
    ChangeOfIdentity,
    ChangeOfLocation,
    ChangeOfOrigin,
    TrainActivation,
    TrainCancellation,
    TrainMovement,
    TrainReinstatement,
)
from live_data.parsers.trust import parse_trust_batch


# "30xxx" STANOX codes fall inside the regional filter (REGIONAL_STANOX_PREFIXES
# includes "30"). "80xxx" does not and must be discarded.
_REGIONAL_STANOX = "30123"
_OTHER_STANOX = "80123"


def _body(msg_type: str, body: dict) -> str:
    return json.dumps([{"header": {"msg_type": msg_type}, "body": body}])


def test_activation_kept_for_regional_stanox():
    frame = _body("0001", {
        "train_id": "1A001",
        "train_uid": "U001",
        "train_service_code": "22200000",
        "toc_id": "EM",
        "schedule_source": "C",
        "schedule_type": "P",
        "sched_origin_stanox": _REGIONAL_STANOX,
        "tp_origin_stanox": "",
        "origin_dep_timestamp": "1700000000000",
        "creation_timestamp": "1700000000000",
    })

    results = parse_trust_batch(frame)

    assert len(results) == 1
    msg_type, model = results[0]
    assert msg_type == "0001"
    assert isinstance(model, TrainActivation)
    assert model.train_id == "1A001"
    assert model.sched_origin_stanox == _REGIONAL_STANOX
    assert model.origin_dep_timestamp == 1700000000000


def test_activation_dropped_for_non_regional_stanox():
    frame = _body("0001", {
        "train_id": "2B002",
        "train_uid": "U002",
        "train_service_code": "",
        "toc_id": "",
        "schedule_source": "",
        "schedule_type": "",
        "sched_origin_stanox": _OTHER_STANOX,
        "tp_origin_stanox": _OTHER_STANOX,
    })

    assert parse_trust_batch(frame) == []


def test_cancellation_kept_for_regional_stanox():
    frame = _body("0002", {
        "train_id": "1A001",
        "train_service_code": "22200000",
        "toc_id": "EM",
        "loc_stanox": _REGIONAL_STANOX,
        "canx_type": "ON CALL",
        "canx_reason_code": "OQ",
        "canx_timestamp": "1700000000000",
    })

    results = parse_trust_batch(frame)

    assert len(results) == 1
    msg_type, model = results[0]
    assert msg_type == "0002"
    assert isinstance(model, TrainCancellation)
    assert model.canx_reason_code == "OQ"


def test_movement_parses_variation_status_and_platform():
    frame = _body("0003", {
        "train_id": "1A001",
        "train_service_code": "22200000",
        "toc_id": "EM",
        "event_type": "DEPARTURE",
        "planned_event_type": "DEPARTURE",
        "loc_stanox": _REGIONAL_STANOX,
        "actual_timestamp": "1700000120000",
        "planned_timestamp": "1700000000000",
        "timetable_variation": "2",
        "variation_status": "LATE",
        "platform": " 3 ",
        "direction_ind": "UP",
    })

    results = parse_trust_batch(frame)

    assert len(results) == 1
    _, model = results[0]
    assert isinstance(model, TrainMovement)
    assert model.event_type == "DEPARTURE"
    assert model.timetable_variation == 2
    assert model.variation_status == "LATE"
    # Platform field should be stripped of its SIRI-style whitespace padding.
    assert model.platform == "3"


def test_reinstatement_keeps_regional_message():
    frame = _body("0005", {
        "train_id": "1A001",
        "train_service_code": "22200000",
        "toc_id": "EM",
        "loc_stanox": _REGIONAL_STANOX,
        "dep_timestamp": "1700000000000",
        "reinstatement_timestamp": "1700000300000",
    })

    results = parse_trust_batch(frame)

    assert len(results) == 1
    _, model = results[0]
    assert isinstance(model, TrainReinstatement)
    assert model.reinstatement_timestamp == 1700000300000


def test_change_of_origin_keeps_regional_message():
    frame = _body("0006", {
        "train_id": "1A001",
        "train_service_code": "22200000",
        "toc_id": "EM",
        "loc_stanox": _REGIONAL_STANOX,
        "reason_code": "YG",
        "coo_timestamp": "1700000300000",
    })

    results = parse_trust_batch(frame)

    assert len(results) == 1
    _, model = results[0]
    assert isinstance(model, ChangeOfOrigin)
    assert model.reason_code == "YG"


def test_change_of_identity_has_no_region_filter():
    # 0007 carries no stanox, so the parser must not silently drop it even
    # when every other field is blank. Needed for the rename path in
    # stomp_listener to fire for any already-tracked regional train.
    frame = _body("0007", {
        "train_id": "1A001",
        "revised_train_id": "1A001Z",
        "train_service_code": "",
        "toc_id": "",
    })

    results = parse_trust_batch(frame)

    assert len(results) == 1
    _, model = results[0]
    assert isinstance(model, ChangeOfIdentity)
    assert model.revised_train_id == "1A001Z"


def test_change_of_location_kept_when_either_stanox_regional():
    # Original stanox outside the region, new stanox inside — still relevant
    # because the train just entered our area.
    frame = _body("0008", {
        "train_id": "1A001",
        "train_service_code": "",
        "toc_id": "",
        "loc_stanox": _REGIONAL_STANOX,
        "original_loc_stanox": _OTHER_STANOX,
        "event_timestamp": "1700000400000",
    })

    results = parse_trust_batch(frame)

    assert len(results) == 1
    _, model = results[0]
    assert isinstance(model, ChangeOfLocation)
    assert model.loc_stanox == _REGIONAL_STANOX
    assert model.original_loc_stanox == _OTHER_STANOX


def test_change_of_location_dropped_when_neither_stanox_regional():
    frame = _body("0008", {
        "train_id": "2B002",
        "train_service_code": "",
        "toc_id": "",
        "loc_stanox": _OTHER_STANOX,
        "original_loc_stanox": _OTHER_STANOX,
    })

    assert parse_trust_batch(frame) == []


def test_unknown_message_type_returns_empty():
    # Network Rail occasionally adds experimental types; parser should ignore.
    frame = _body("9999", {"train_id": "1A001"})
    assert parse_trust_batch(frame) == []


def test_malformed_json_returns_empty_not_raises():
    # A malformed body must not crash the STOMP listener's receive loop.
    assert parse_trust_batch("{not json") == []


def test_batch_with_mixed_messages():
    # Real frames routinely pack several message types together; each should
    # be classified independently.
    frame = json.dumps([
        {"header": {"msg_type": "0001"}, "body": {
            "train_id": "1A001",
            "train_uid": "U001",
            "train_service_code": "",
            "toc_id": "",
            "schedule_source": "",
            "schedule_type": "",
            "sched_origin_stanox": _REGIONAL_STANOX,
            "tp_origin_stanox": "",
        }},
        {"header": {"msg_type": "0003"}, "body": {
            "train_id": "1A001",
            "train_service_code": "",
            "toc_id": "",
            "event_type": "ARRIVAL",
            "planned_event_type": "ARRIVAL",
            "loc_stanox": _REGIONAL_STANOX,
        }},
        {"header": {"msg_type": "0003"}, "body": {
            "train_id": "2B002",
            "train_service_code": "",
            "toc_id": "",
            "event_type": "ARRIVAL",
            "planned_event_type": "ARRIVAL",
            "loc_stanox": _OTHER_STANOX,  # dropped by region filter
        }},
    ])

    results = parse_trust_batch(frame)
    msg_types = [mt for mt, _ in results]

    assert msg_types == ["0001", "0003"]
