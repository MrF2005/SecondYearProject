"""
Stop-level routing graph built from parsed bus/rail data, plus a Dijkstra
router that handles line and mode transfers.

Graph shape:
    adjacency[from_atco] = [(to_atco, line, runtime_seconds, mode), ...]
    stop_names[atco]     = human-readable stop name

Router returns a sequence of "legs" where each leg is a continuous ride on one
line, with a transfer penalty applied whenever the line changes. Bus↔rail
transfers cost more than same-mode transfers because they typically involve
walking between separate stops.
"""
from __future__ import annotations

import heapq
import logging
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple

log = logging.getLogger(__name__)

# Same-mode transfer (bus↔bus or train↔train): typical walk+wait at a
# transfer stop. 5 min keeps direct one-line rides preferred.
SAME_MODE_TRANSFER_S = 300
# Cross-mode (bus↔train): extra time walking between a bus stop and a
# railway station platform, plus longer headways for rail.
CROSS_MODE_TRANSFER_S = 600


Edge = Tuple[str, str, int, str]  # (to_atco, line, runtime_s, mode)


@dataclass
class Leg:
    line: str
    mode: str              # "bus" or "train"
    from_atco: str
    to_atco: str
    from_name: str
    to_name: str
    stops: List[str]       # ordered ATCO codes ridden on this line
    seconds: int           # total ride time (excluding transfer penalty)


@dataclass
class Route:
    origin_atco: str
    destination_atco: str
    legs: List[Leg]
    total_seconds: int
    transfers: int

    @property
    def total_minutes(self) -> int:
        return self.total_seconds // 60


@dataclass
class Graph:
    adjacency: Dict[str, List[Edge]] = field(default_factory=dict)
    stop_names: Dict[str, str] = field(default_factory=dict)
    version: int = 0  # bumped on every rebuild; used as cache-invalidation key

    @property
    def stop_count(self) -> int:
        return len(self.stop_names)

    @property
    def edge_count(self) -> int:
        return sum(len(v) for v in self.adjacency.values())


def build_graph(parsed_docs: Iterable) -> Graph:
    """
    Combine many parsed documents into a single graph.

    Each doc exposes:
      - stops: Dict[atco, name]
      - edges: List[(from, to, line, runtime_s, mode)]

    When the same (from, to, line) edge appears in multiple sources (same
    line across service variants), we keep the shortest runtime — optimistic
    but reasonable for a best-case router.
    """
    g = Graph()
    # Dedupe key: (from, to, line) → (best_weight, mode)
    best: Dict[Tuple[str, str, str], Tuple[int, str]] = {}

    for doc in parsed_docs:
        for atco, name in doc.stops.items():
            # First writer wins for names; different docs sometimes disagree.
            g.stop_names.setdefault(atco, name)

        for edge in doc.edges:
            # Support both legacy 4-tuple (no mode) and new 5-tuple.
            if len(edge) == 5:
                frm, to, line, rt, mode = edge
            else:
                frm, to, line, rt = edge
                mode = "bus"
            if frm == to:
                continue
            key = (frm, to, line)
            if key not in best or rt < best[key][0]:
                best[key] = (rt, mode)

    for (frm, to, line), (rt, mode) in best.items():
        g.adjacency.setdefault(frm, []).append((to, line, rt, mode))
        # Ensure destination shows up in stop_names even if it's a dead-end
        g.stop_names.setdefault(to, g.stop_names.get(to, to))
        g.stop_names.setdefault(frm, g.stop_names.get(frm, frm))

    log.info("Graph built: %d stops, %d edges", g.stop_count, g.edge_count)
    return g


def _transfer_penalty(prev_line: str, prev_mode: str,
                      edge_line: str, edge_mode: str) -> int:
    if not prev_line:  # first boarding from origin
        return 0
    if prev_line == edge_line and prev_mode == edge_mode:
        return 0
    if prev_mode == edge_mode:
        return SAME_MODE_TRANSFER_S
    return CROSS_MODE_TRANSFER_S


def _dijkstra_multi(g: Graph, origins: Iterable[str], destinations: Iterable[str],
                    max_seconds: int):
    """
    One-shot multi-source → multi-target Dijkstra.

    Seeds every origin with cost 0. Tracks the origin_of each state through
    the parent chain so we can reconstruct (origin → destination) pairs from
    a single traversal. Returns:
        results: dict[dest_atco] → (cost, final_state, origin_atco)
        parent:  shared parent map for reconstruction
    """
    dest_set = {d for d in destinations if d}
    heap: List[Tuple[int, str, str, str]] = []
    best_cost: Dict[Tuple[str, str, str], int] = {}
    parent: Dict[Tuple[str, str, str],
                 Tuple[str, str, str, str, int, str]] = {}
    origin_of: Dict[Tuple[str, str, str], str] = {}

    for o in origins:
        if not o:
            continue
        if o not in g.adjacency and o not in g.stop_names:
            continue
        state = (o, "", "")
        best_cost[state] = 0
        origin_of[state] = o
        heapq.heappush(heap, (0, o, "", ""))

    results: Dict[str, Tuple[int, Tuple[str, str, str], str]] = {}
    # We claim a destination as soon as the first (i.e. cheapest) state
    # for that atco is popped. Further states at the same atco are ignored.
    claimed: set = set()
    remaining = set(dest_set)

    while heap and remaining:
        cost, atco, line, mode = heapq.heappop(heap)
        if cost > max_seconds:
            break
        state = (atco, line, mode)
        if cost != best_cost.get(state, -1):
            continue

        if atco in remaining and atco not in claimed:
            results[atco] = (cost, state, origin_of[state])
            claimed.add(atco)
            remaining.discard(atco)
            if not remaining:
                break

        parent_origin = origin_of[state]
        for to_atco, edge_line, rt, edge_mode in g.adjacency.get(atco, ()):
            transfer = _transfer_penalty(line, mode, edge_line, edge_mode)
            new_cost = cost + rt + transfer
            child = (to_atco, edge_line, edge_mode)
            if new_cost < best_cost.get(child, 1 << 30):
                best_cost[child] = new_cost
                parent[child] = (atco, line, mode, edge_line, rt, edge_mode)
                origin_of[child] = parent_origin
                heapq.heappush(heap, (new_cost, to_atco, edge_line, edge_mode))

    return results, parent


def route(g: Graph, origin: str, destination: str,
          *, max_seconds: int = 4 * 3600) -> Optional[Route]:
    """
    Single-origin / single-destination Dijkstra. Kept for backward compat —
    most callers should prefer :func:`route_multi_source`.
    """
    if origin == destination:
        return None
    results, parent = _dijkstra_multi(g, [origin], [destination], max_seconds)
    hit = results.get(destination)
    if not hit:
        return None
    cost, final_state, origin_atco = hit
    return _reconstruct(g, parent, origin_atco, final_state, cost)


def route_multi_source(g: Graph, origins: Iterable[str], destinations: Iterable[str],
                       *, max_seconds: int = 4 * 3600) -> Dict[str, Route]:
    """
    Run one Dijkstra from all origins and reconstruct the best Route for each
    destination in one pass. Caller should filter out (origin, destination)
    pairs they don't want before calling. Returns: {destination_atco → Route}.
    """
    origins = [o for o in origins if o]
    destinations = [d for d in destinations if d]
    if not origins or not destinations:
        return {}
    results, parent = _dijkstra_multi(g, origins, destinations, max_seconds)
    out: Dict[str, Route] = {}
    for dest_atco, (cost, final_state, origin_atco) in results.items():
        out[dest_atco] = _reconstruct(g, parent, origin_atco, final_state, cost)
    return out


def _reconstruct(g: Graph,
                 parent: Dict[Tuple[str, str, str],
                              Tuple[str, str, str, str, int, str]],
                 origin: str,
                 final_state: Tuple[str, str, str],
                 total_cost: int) -> Route:
    """
    Walk the parent pointers backward, emit legs grouped by (line, mode).

    ``total_cost`` comes straight from Dijkstra — already includes every
    transfer penalty the search actually incurred — so we skip the second
    penalty-accumulation pass.
    """
    # Reverse edge list: (from, to, line, runtime, mode)
    edges: List[Tuple[str, str, str, int, str]] = []
    state = final_state
    while state in parent:
        prev_atco, prev_line, prev_mode, edge_line, rt, edge_mode = parent[state]
        edges.append((prev_atco, state[0], edge_line, rt, edge_mode))
        state = (prev_atco, prev_line, prev_mode)
    edges.reverse()

    legs: List[Leg] = []
    if edges:
        current_line = edges[0][2]
        current_mode = edges[0][4]
        leg_from = edges[0][0]
        leg_stops = [edges[0][0]]
        leg_seconds = 0

        for frm, to, line, rt, mode in edges:
            same_segment = (line == current_line and mode == current_mode)
            if not same_segment:
                legs.append(Leg(
                    line=current_line,
                    mode=current_mode,
                    from_atco=leg_from,
                    to_atco=leg_stops[-1],
                    from_name=g.stop_names.get(leg_from, leg_from),
                    to_name=g.stop_names.get(leg_stops[-1], leg_stops[-1]),
                    stops=leg_stops[:],
                    seconds=leg_seconds,
                ))
                current_line = line
                current_mode = mode
                leg_from = frm
                leg_stops = [frm]
                leg_seconds = 0
            leg_stops.append(to)
            leg_seconds += rt

        legs.append(Leg(
            line=current_line,
            mode=current_mode,
            from_atco=leg_from,
            to_atco=leg_stops[-1],
            from_name=g.stop_names.get(leg_from, leg_from),
            to_name=g.stop_names.get(leg_stops[-1], leg_stops[-1]),
            stops=leg_stops[:],
            seconds=leg_seconds,
        ))

    return Route(
        origin_atco=origin,
        destination_atco=final_state[0],
        legs=legs,
        total_seconds=total_cost,
        transfers=max(0, len(legs) - 1),
    )
