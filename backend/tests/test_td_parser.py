# AI-assisted: Claude Sonnet 4.6, 2026-04-20
"""
Tests for the Train Describer (TD) batch parser.

Covers C-class berth stepping (CA/CB/CC), the CT heartbeat skip, and the
S-class signalling state updates (SF/SG/SH) — plus the regional area
filter that keeps TD throughput manageable.
"""
from __future__ import annotations

import json

from live_data.models import (
    TDBerthCancel,
    TDBerthInterpose,
    TDBerthStep,
    TDSignalUpdate,
)
from live_data.parsers.td import parse_td_batch


# "PX" is in REGIONAL_TD_AREAS (Preston). "XX" is not — used to exercise
# the area filter without adding a regional area code.
_REGIONAL_AREA = "PX"
_OTHER_AREA = "XX"


def _frame(*messages: dict) -> str:
    return json.dumps(list(messages))


def test_ca_step_produces_berth_step_model():
    raw = _frame({"CA_MSG": {
        "area_id": _REGIONAL_AREA,
        "from": "0001",
        "to": "0002",
        "descr": "1A01",
        "time": "1700000000000",
    }})

    results = parse_td_batch(raw)

    assert len(results) == 1
    msg_type, model = results[0]
    assert msg_type == "CA"
    assert isinstance(model, TDBerthStep)
    assert model.from_berth == "0001"
    assert model.to_berth == "0002"
    assert model.descr == "1A01"
    assert model.timestamp == 1700000000000


def test_cb_cancel_produces_berth_cancel_model():
    raw = _frame({"CB_MSG": {
        "area_id": _REGIONAL_AREA,
        "from": "0001",
        "descr": "1A01",
        "time": "1700000000000",
    }})

    results = parse_td_batch(raw)

    assert len(results) == 1
    msg_type, model = results[0]
    assert msg_type == "CB"
    assert isinstance(model, TDBerthCancel)
    assert model.from_berth == "0001"


def test_cc_interpose_produces_berth_interpose_model():
    raw = _frame({"CC_MSG": {
        "area_id": _REGIONAL_AREA,
        "to": "0005",
        "descr": "2B02",
        "time": "1700000000000",
    }})

    results = parse_td_batch(raw)

    assert len(results) == 1
    msg_type, model = results[0]
    assert msg_type == "CC"
    assert isinstance(model, TDBerthInterpose)
    assert model.to_berth == "0005"


def test_ct_heartbeat_is_skipped():
    # CT is just "TD area is alive"; the parser discards these outright so
    # they don't flood the store with no-op updates.
    raw = _frame({"CT_MSG": {
        "area_id": _REGIONAL_AREA,
        "time": "1700000000000",
    }})

    assert parse_td_batch(raw) == []


def test_sf_signal_update_produces_signal_model():
    raw = _frame({"SF_MSG": {
        "area_id": _REGIONAL_AREA,
        "address": "0F",
        "data": "A5",
        "time": "1700000000000",
    }})

    results = parse_td_batch(raw)

    assert len(results) == 1
    msg_type, model = results[0]
    assert msg_type == "SF"
    assert isinstance(model, TDSignalUpdate)
    assert model.address == "0F"
    assert model.data == "A5"


def test_sg_signal_refresh_produces_signal_model():
    raw = _frame({"SG_MSG": {
        "area_id": _REGIONAL_AREA,
        "address": "02",
        "data": "3C",
        "time": "1700000000000",
    }})

    results = parse_td_batch(raw)

    assert len(results) == 1
    msg_type, _ = results[0]
    assert msg_type == "SG"


def test_sh_signal_heartbeat_produces_signal_model():
    raw = _frame({"SH_MSG": {
        "area_id": _REGIONAL_AREA,
        "address": "04",
        "data": "01",
        "time": "1700000000000",
    }})

    results = parse_td_batch(raw)

    assert len(results) == 1
    msg_type, _ = results[0]
    assert msg_type == "SH"


def test_out_of_region_ca_dropped_when_filter_enabled():
    raw = _frame({"CA_MSG": {
        "area_id": _OTHER_AREA,
        "from": "0001",
        "to": "0002",
        "descr": "1A01",
        "time": "1700000000000",
    }})

    assert parse_td_batch(raw, filter_areas=True) == []


def test_out_of_region_ca_kept_when_filter_disabled():
    # Tests can opt out of region filtering to exercise the parser shape
    # without needing a regional area id.
    raw = _frame({"CA_MSG": {
        "area_id": _OTHER_AREA,
        "from": "0001",
        "to": "0002",
        "descr": "1A01",
        "time": "1700000000000",
    }})

    results = parse_td_batch(raw, filter_areas=False)
    assert len(results) == 1


def test_malformed_json_returns_empty_not_raises():
    assert parse_td_batch("definitely not json") == []


def test_mixed_batch_parses_each_message_independently():
    raw = _frame(
        {"CA_MSG": {
            "area_id": _REGIONAL_AREA,
            "from": "0001", "to": "0002",
            "descr": "1A01", "time": "1700000000000",
        }},
        {"CB_MSG": {
            "area_id": _REGIONAL_AREA,
            "from": "0003",
            "descr": "2B02", "time": "1700000001000",
        }},
        {"SF_MSG": {
            "area_id": _REGIONAL_AREA,
            "address": "0F", "data": "A5",
            "time": "1700000002000",
        }},
        {"CA_MSG": {  # discarded by area filter
            "area_id": _OTHER_AREA,
            "from": "0009", "to": "0010",
            "descr": "3C03", "time": "1700000003000",
        }},
    )

    results = parse_td_batch(raw)
    msg_types = [mt for mt, _ in results]

    assert msg_types == ["CA", "CB", "SF"]


def test_invalid_timestamp_defaults_to_zero():
    # The parser must not crash on non-numeric timestamps coming from the
    # upstream feed — instead it coerces to 0 via _safe_int.
    raw = _frame({"CA_MSG": {
        "area_id": _REGIONAL_AREA,
        "from": "0001", "to": "0002",
        "descr": "1A01",
        "time": "not-a-number",
    }})

    results = parse_td_batch(raw)
    assert len(results) == 1
    _, model = results[0]
    assert model.timestamp == 0
