"""
Streaming parser for Network Rail CIF schedule data (JSONL format).

The upstream `/rail/schedule` endpoint serves `toc-full.gz` — ~120 MB gzipped
(~500 MB uncompressed) JSONL, one JSON object per line. Three record types
matter for routing:

  - ``TiplocV1``: station directory entries (TIPLOC → human name).
  - ``JsonScheduleV1``: one train's schedule, with a list of calling points.
  - ``JsonAssociationV1``: train joins/splits — not used here.

Routing output matches the TransXChange parser shape so both feeds plug into
the same graph builder:

  - ``stops``: {atco: common_name} where atco = ``"9100" + TIPLOC.strip()``
    (matches the NaPTAN convention for rail stations).
  - ``edges``: [(from_atco, to_atco, line, runtime_s, mode="train")] where
    ``line`` is the ATOC code (operator) translated to a friendly name via
    ``TOC_NAMES``.

We only emit edges between consecutive *public* calling points (locations
with ``public_arrival``/``public_departure``), so pass-through timing points
become invisible to the router — a passenger can't board or alight there.

Schedules filtered out:
  - STP indicator "C" (cancellation).
  - ``schedule_end_date`` earlier than ``active_on`` (stale).
  - ``schedule_days_runs`` with no weekday bits set (weekend-only /
    one-off schedules would skew median runtimes for the typical case).
"""
from __future__ import annotations

import gzip
import json
import logging
from collections import defaultdict
from datetime import date
from io import BufferedReader
from typing import BinaryIO, Dict, Iterable, Iterator, List, Optional, Tuple

log = logging.getLogger(__name__)


# ATOC / TOC code → user-facing name. Unknown codes fall back to the raw code.
TOC_NAMES = {
    "AW": "Transport for Wales",
    "CC": "c2c",
    "CH": "Chiltern",
    "CS": "Caledonian Sleeper",
    "EM": "East Midlands",
    "ES": "Eurostar",
    "GC": "Grand Central",
    "GN": "Great Northern",
    "GR": "LNER",
    "GW": "Great Western",
    "GX": "Gatwick Express",
    "HT": "Hull Trains",
    "HX": "Heathrow Express",
    "IL": "Island Line",
    "LD": "Lumo",
    "LE": "Greater Anglia",
    "LM": "West Midlands",
    "LO": "London Overground",
    "LT": "London Underground",
    "ME": "Merseyrail",
    "NT": "Northern",
    "SE": "Southeastern",
    "SN": "Southern",
    "SR": "ScotRail",
    "SW": "South Western",
    "TL": "Thameslink",
    "TP": "TransPennine Express",
    "TW": "Tyne & Wear Metro",
    "VT": "Avanti West Coast",
    "XC": "CrossCountry",
    "XR": "Elizabeth line",
}


class ParsedCif:
    """Same shape as ``ParsedTxc`` so ``build_graph`` can consume both."""
    __slots__ = ("stops", "edges")

    def __init__(self) -> None:
        self.stops: Dict[str, str] = {}
        # (from_atco, to_atco, line, runtime_s, mode)
        self.edges: List[Tuple[str, str, str, int, str]] = []


def tiploc_to_atco(tiploc: str) -> str:
    """Convert a TIPLOC like 'LANCSTR' to the NaPTAN rail ATCO '9100LANCSTR'."""
    return f"9100{(tiploc or '').strip()}"


def _parse_hhmm(s: Optional[str]) -> Optional[int]:
    """
    Parse CIF HHMM (optionally suffixed 'H' for half-minute) into minutes.

    Half-minute markers are rounded down to the minute — our runtimes are
    aggregated via median, so sub-minute jitter is lost in the noise.
    """
    if not s:
        return None
    s = s.strip()
    if s.endswith("H") or s.endswith("h"):
        s = s[:-1]
    if len(s) != 4 or not s.isdigit():
        return None
    h = int(s[:2])
    m = int(s[2:])
    if h > 23 or m > 59:
        return None
    return h * 60 + m


def _runtime_seconds(dep_hhmm: str, arr_hhmm: str) -> Optional[int]:
    """
    Minutes between departure and next arrival, handling midnight rollover.

    A rail journey longer than 24h would wrap around and produce a bogus tiny
    runtime — return None in that edge case so we don't pollute the graph.
    Returns None if either time is unparseable.
    """
    dep = _parse_hhmm(dep_hhmm)
    arr = _parse_hhmm(arr_hhmm)
    if dep is None or arr is None:
        return None
    diff = arr - dep
    if diff < 0:
        diff += 24 * 60  # crossed midnight
    if diff == 0 or diff > 12 * 60:
        # Zero minutes = same-minute hop (unreliable), >12h = almost certainly
        # day-wrap on a journey we shouldn't be modelling as one edge.
        return None
    return diff * 60


def _runs_on_weekday(days_runs: str) -> bool:
    """CIF bitstring is MTWTFSS — True if any of positions 0-4 are '1'."""
    if not days_runs or len(days_runs) < 5:
        return False
    return any(c == "1" for c in days_runs[:5])


def _parse_date(s: Optional[str]) -> Optional[date]:
    if not s:
        return None
    try:
        y, m, d = s.split("-")
        return date(int(y), int(m), int(d))
    except (ValueError, AttributeError):
        return None


def _public_calling_points(schedule_locations: List[dict]) -> List[Tuple[str, Optional[str], Optional[str]]]:
    """
    Extract (tiploc, public_arrival, public_departure) for stops a passenger
    can actually use. Pass-through timing points (``pass`` only) are skipped.
    Returns in schedule order.
    """
    out: List[Tuple[str, Optional[str], Optional[str]]] = []
    for loc in schedule_locations or []:
        lt = loc.get("location_type")
        tiploc = loc.get("tiploc_code") or ""
        if not tiploc:
            continue

        if lt == "LO":
            dep = loc.get("public_departure") or loc.get("departure")
            if dep:
                out.append((tiploc, None, dep))
        elif lt == "LI":
            # Intermediate: must have public times to be a real passenger stop.
            arr = loc.get("public_arrival")
            dep = loc.get("public_departure")
            if arr and dep:
                out.append((tiploc, arr, dep))
            # else: pass-only timing point — skip silently.
        elif lt == "LT":
            arr = loc.get("public_arrival") or loc.get("arrival")
            if arr:
                out.append((tiploc, arr, None))
    return out


def _line_label(atoc: Optional[str]) -> str:
    """ATOC code → friendly TOC name (fallback to raw code or '?')."""
    code = (atoc or "").strip().upper()
    if not code:
        return "?"
    return TOC_NAMES.get(code, code)


def parse_cif_stream(stream: Iterable[bytes],
                     *,
                     active_on: Optional[date] = None) -> ParsedCif:
    """
    Stream a CIF JSONL feed (one object per line) into a ParsedCif.

    The caller is responsible for decompression — we accept an iterable of
    lines so the caller can pipe a ``gzip.GzipFile`` or plain file handle.

    Runtime for each (from, to, line) edge is the median of all observed
    inter-stop times across schedules running on a typical weekday.

    Args:
        stream:     Iterable of raw lines (bytes).
        active_on:  Date against which we filter out schedules whose
                    ``schedule_end_date`` has passed. Defaults to today.
    """
    active_on = active_on or date.today()
    out = ParsedCif()

    # Accumulate samples per (from_atco, to_atco, line) and take median at the
    # end. We also track (TIPLOC) names from TiplocV1 records so stops[] can
    # resolve out-of-region stations (e.g. Manchester Piccadilly).
    samples: Dict[Tuple[str, str, str], List[int]] = defaultdict(list)
    tiploc_names: Dict[str, str] = {}

    total = 0
    kept = 0
    for raw in stream:
        total += 1
        if not raw:
            continue
        try:
            rec = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            continue

        if "TiplocV1" in rec:
            t = rec["TiplocV1"]
            tiploc = (t.get("tiploc_code") or "").strip()
            if not tiploc:
                continue
            name = (t.get("tps_description")
                    or t.get("description")
                    or tiploc)
            tiploc_names[tiploc] = _pretty_name(name)
            continue

        sched = rec.get("JsonScheduleV1")
        if not sched:
            continue

        if sched.get("CIF_stp_indicator") == "C":
            continue

        end_date = _parse_date(sched.get("schedule_end_date"))
        if end_date and end_date < active_on:
            continue

        if not _runs_on_weekday(sched.get("schedule_days_runs") or ""):
            continue

        seg = sched.get("schedule_segment") or {}
        locations = seg.get("schedule_location")
        if not locations:
            continue

        points = _public_calling_points(locations)
        if len(points) < 2:
            continue

        line = _line_label(sched.get("atoc_code"))

        for i in range(len(points) - 1):
            frm_tiploc, _arr_from, dep_from = points[i]
            to_tiploc, arr_to, _dep_to = points[i + 1]
            if not dep_from or not arr_to:
                continue
            rt = _runtime_seconds(dep_from, arr_to)
            if rt is None:
                continue
            frm_atco = tiploc_to_atco(frm_tiploc)
            to_atco = tiploc_to_atco(to_tiploc)
            if frm_atco == to_atco:
                continue
            samples[(frm_atco, to_atco, line)].append(rt)
            kept += 1

    # Resolve station names for every TIPLOC that appears as an edge endpoint.
    endpoint_tiplocs = set()
    for frm_atco, to_atco, _line in samples.keys():
        endpoint_tiplocs.add(frm_atco[4:])
        endpoint_tiplocs.add(to_atco[4:])
    for t in endpoint_tiplocs:
        out.stops[tiploc_to_atco(t)] = tiploc_names.get(t, t)

    # Collapse per-triple samples to the median runtime.
    import statistics
    for (frm, to, line), runs in samples.items():
        rt = int(statistics.median(runs))
        out.edges.append((frm, to, line, rt, "train"))

    log.info(
        "CIF parsed: %d records, %d edge samples, %d unique edges, %d stations",
        total, kept, len(out.edges), len(out.stops),
    )
    return out


def _pretty_name(raw: str) -> str:
    """CIF TIPLOC descriptions are ALLCAPS — title-case for UI display."""
    s = (raw or "").strip()
    if not s:
        return s
    # Collapse repeated whitespace from fixed-width CIF descriptions.
    s = " ".join(s.split())
    # Preserve ordinals / abbreviations a naive title() would mangle.
    return s.title()


def iter_jsonl_gz(fileobj: BinaryIO) -> Iterator[bytes]:
    """Wrap a binary file-like in a streaming gzip reader, yielding lines."""
    with gzip.GzipFile(fileobj=fileobj) as gz:
        reader = BufferedReader(gz)  # type: ignore[arg-type]
        for line in reader:
            yield line
