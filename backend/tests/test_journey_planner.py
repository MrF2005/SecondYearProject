# AI-assisted: Claude Sonnet 4.6, 2026-04-20
"""
Tests for the Dijkstra journey planner and the ``journey_planner`` service.

Directly exercises the graph router (single-mode path, multi-modal path,
same-origin/destination rejection) and then the higher-level planner which
also applies the short-walk filter and NaPTAN name resolution.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

import pytest

from live_data.graph import (
    CROSS_MODE_TRANSFER_S,
    Graph,
    SAME_MODE_TRANSFER_S,
    build_graph,
    route,
    route_multi_source,
)


@dataclass
class _FakeDoc:
    """Minimal shape accepted by ``build_graph``."""
    stops: dict
    edges: List[Tuple[str, str, str, int, str]]


def _linear_graph(stop_runtime_s: int = 180) -> Graph:
    """A → B → C, single bus line."""
    doc = _FakeDoc(
        stops={"A": "Alpha", "B": "Beta", "C": "Charlie"},
        edges=[
            ("A", "B", "BUS1", stop_runtime_s, "bus"),
            ("B", "C", "BUS1", stop_runtime_s, "bus"),
        ],
    )
    return build_graph([doc])


def _branching_graph() -> Graph:
    """A → B → C on BUS1, and A → C directly on a slower BUS9."""
    doc = _FakeDoc(
        stops={"A": "Alpha", "B": "Beta", "C": "Charlie"},
        edges=[
            ("A", "B", "BUS1", 180, "bus"),
            ("B", "C", "BUS1", 180, "bus"),
            # Slow direct alternative: beats the transferring path only
            # when the transfer penalty would outweigh the detour.
            ("A", "C", "BUS9", 600, "bus"),
        ],
    )
    return build_graph([doc])


def _multimodal_graph() -> Graph:
    """A (bus) → B (bus+rail interchange) → C (rail)."""
    doc = _FakeDoc(
        stops={"A": "Alpha", "B": "Beta", "C": "Charlie"},
        edges=[
            ("A", "B", "BUS1", 300, "bus"),
            ("B", "C", "RAIL1", 420, "train"),
        ],
    )
    return build_graph([doc])


def test_route_returns_none_when_origin_equals_destination():
    g = _linear_graph()
    assert route(g, "A", "A") is None


def test_route_finds_direct_same_line_path():
    g = _linear_graph()
    r = route(g, "A", "C")

    assert r is not None
    assert r.origin_atco == "A"
    assert r.destination_atco == "C"
    # Two back-to-back edges on the same line = one leg, no transfers.
    assert len(r.legs) == 1
    assert r.legs[0].line == "BUS1"
    assert r.transfers == 0
    # Pure ride time, no transfer penalty because line never changes.
    assert r.total_seconds == 360


def test_route_prefers_shorter_path_when_alternatives_exist():
    g = _branching_graph()
    r = route(g, "A", "C")

    assert r is not None
    # Two-hop on BUS1 (360s) beats the 600s direct run.
    assert len(r.legs) == 1
    assert r.legs[0].line == "BUS1"
    assert r.total_seconds == 360


def test_multimodal_route_splits_into_bus_and_rail_legs():
    g = _multimodal_graph()
    r = route(g, "A", "C")

    assert r is not None
    assert len(r.legs) == 2
    assert r.legs[0].mode == "bus"
    assert r.legs[1].mode == "train"
    assert r.transfers == 1
    # Bus ride + rail ride + cross-mode transfer penalty.
    assert r.total_seconds == 300 + 420 + CROSS_MODE_TRANSFER_S


def test_route_returns_none_for_unreachable_destination():
    doc = _FakeDoc(
        stops={"A": "Alpha", "X": "Isolated"},
        edges=[("A", "B", "BUS1", 180, "bus")],
    )
    g = build_graph([doc])

    # X exists in stop_names but has no inbound edge from A's component.
    assert route(g, "A", "X") is None


def test_route_multi_source_returns_best_per_destination():
    # Two origins (A and A2) converge on B via different lines; the router
    # should pick the cheapest origin for each destination in one pass.
    doc = _FakeDoc(
        stops={"A": "Alpha", "A2": "Alpha-2", "B": "Beta"},
        edges=[
            ("A", "B", "BUS1", 600, "bus"),
            ("A2", "B", "BUS2", 200, "bus"),
        ],
    )
    g = build_graph([doc])

    routes = route_multi_source(g, ["A", "A2"], ["B"])

    assert "B" in routes
    r = routes["B"]
    assert r.origin_atco == "A2"
    assert r.total_seconds == 200


def test_same_mode_transfer_penalty_is_applied_when_line_changes():
    # A → B on BUS1, then B → C on BUS2 forces a same-mode transfer and its
    # SAME_MODE_TRANSFER_S penalty should show up in total_seconds.
    doc = _FakeDoc(
        stops={"A": "Alpha", "B": "Beta", "C": "Charlie"},
        edges=[
            ("A", "B", "BUS1", 180, "bus"),
            ("B", "C", "BUS2", 240, "bus"),
        ],
    )
    g = build_graph([doc])

    r = route(g, "A", "C")
    assert r is not None
    assert len(r.legs) == 2
    assert r.transfers == 1
    assert r.total_seconds == 180 + 240 + SAME_MODE_TRANSFER_S


# ---------------------------------------------------------------------------
# ``journey_planner`` service wiring
# ---------------------------------------------------------------------------
def test_planner_rejects_identical_origin_and_destination(monkeypatch):
    """Identical queries short-circuit without ever touching the graph."""
    from services import journey_planner

    monkeypatch.setattr(journey_planner, "get_graph",
                        lambda: pytest.fail("graph should not be loaded"))
    monkeypatch.setattr(journey_planner.naptan_service, "find_stops",
                        lambda *a, **k: pytest.fail("naptan should not be queried"))

    assert journey_planner.plan("Lancaster", "Lancaster") == []


def test_planner_returns_empty_when_graph_unavailable(monkeypatch):
    from services import journey_planner

    monkeypatch.setattr(journey_planner, "get_graph", lambda: None)
    # Stub the NaPTAN lookup so we can tell graph-missing apart from
    # stop-lookup-failed by the empty return.
    monkeypatch.setattr(journey_planner.naptan_service, "find_stops",
                        lambda *a, **k: [{"atco_code": "STOP1"}])

    assert journey_planner.plan("Alpha", "Beta") == []


def test_planner_rejects_candidates_closer_than_short_walk(monkeypatch):
    """Two stops with the same name but only 200 m apart are filtered out."""
    from services import journey_planner

    g = _linear_graph()
    monkeypatch.setattr(journey_planner, "get_graph", lambda: g)

    # Both "origin" and "destination" resolve to adjacent coords (≈50 m).
    monkeypatch.setattr(journey_planner.naptan_service, "find_stops",
                        lambda query, limit: [{
                            "atco_code": "A",
                            "common_name": "Spot",
                            "latitude": 54.0478,
                            "longitude": -2.8055,
                        }] if query == "X" else [{
                            "atco_code": "B",
                            "common_name": "Spot",
                            "latitude": 54.0479,
                            "longitude": -2.8056,
                        }])

    assert journey_planner.plan("X", "Y") == []


def test_planner_emits_multi_modal_journey_with_mixed_mode(monkeypatch):
    from services import journey_planner

    g = _multimodal_graph()
    monkeypatch.setattr(journey_planner, "get_graph", lambda: g)

    stops_by_query = {
        "origin": [{
            "atco_code": "A",
            "common_name": "Alpha",
            "latitude": 54.00,
            "longitude": -2.90,
        }],
        "dest": [{
            "atco_code": "C",
            "common_name": "Charlie",
            "latitude": 54.10,
            "longitude": -2.70,
        }],
    }
    monkeypatch.setattr(journey_planner.naptan_service, "find_stops",
                        lambda query, limit: stops_by_query[query])

    results = journey_planner.plan("origin", "dest")

    assert len(results) == 1
    journey = results[0]
    assert journey["mode"] == "mixed"
    leg_modes = [step["mode"] for step in journey["steps"]]
    assert "bus" in leg_modes and "train" in leg_modes
    assert journey["start"] == "Alpha"
    assert journey["destination"] == "Charlie"
