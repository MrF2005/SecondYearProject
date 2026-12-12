"""
Streaming parser for TransXChange (TXC) 2.4 schedule XML.

Extracts just enough to build a stop-level routing graph:
  - stops      : {atco_code: common_name}
  - edges      : [(from_atco, to_atco, line, runtime_seconds), ...]
  - lines      : {line_id: line_name}

We do NOT keep full vehicle-journey timetables in memory. Edge weights use the
median RunTime seen across all VehicleJourneyTimingLinks that reference a given
JourneyPatternTimingLink, falling back to a default (120s) when a timing link
has no usable runtimes.

File sizes range from a few MB to 30+ MB, so this uses iterparse and clears
elements after processing to keep memory bounded.
"""
from __future__ import annotations

import io
import logging
import re
import statistics
from typing import Dict, Iterable, List, Tuple

import xml.etree.ElementTree as ET

log = logging.getLogger(__name__)

TXC_NS = "http://www.transxchange.org.uk/"
DEFAULT_RUNTIME_S = 120  # Fallback when a timing link has no samples.
ISO_DURATION = re.compile(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")


def _local(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _parse_duration_s(text: str | None) -> int | None:
    """Parse an ISO-8601 duration like PT2M30S into seconds. None if unparseable or zero."""
    if not text:
        return None
    m = ISO_DURATION.match(text)
    if not m:
        return None
    h, mi, s = (int(x) if x else 0 for x in m.groups())
    total = h * 3600 + mi * 60 + s
    return total or None


class ParsedTxc:
    __slots__ = ("stops", "edges", "line")

    def __init__(self) -> None:
        self.stops: Dict[str, str] = {}
        # (from_atco, to_atco, line, runtime_s, mode)
        self.edges: List[Tuple[str, str, str, int, str]] = []
        self.line: str = ""


def parse_txc(source: bytes | io.IOBase) -> ParsedTxc:
    """
    Parse a TransXChange XML document into stops + edges tagged with a line name.

    Strategy:
      1. First pass collects AnnotatedStopPointRef → stop names, LineName, and
         JourneyPatternTimingLink → (from_atco, to_atco) id mapping.
      2. Second pass over VehicleJourneyTimingLink aggregates RunTimes per JPTL.
      3. Emit one edge per JPTL, weighted by the median of observed runtimes.

    We do both passes in one iterparse by clearing only subtrees we've finished.
    """
    if isinstance(source, bytes):
        source = io.BytesIO(source)

    out = ParsedTxc()
    jptl_pair: Dict[str, Tuple[str, str]] = {}
    jptl_runtimes: Dict[str, List[int]] = {}

    ctx = ET.iterparse(source, events=("end",))
    for _, elem in ctx:
        tag = _local(elem.tag)

        if tag == "AnnotatedStopPointRef":
            atco = _child_text(elem, "StopPointRef")
            name = _child_text(elem, "CommonName")
            if atco and name:
                out.stops[atco] = name
            elem.clear()

        elif tag == "Line" and not out.line:
            ln = _child_text(elem, "LineName")
            if ln:
                out.line = ln
            # Don't clear — parent Service may still be in progress.

        elif tag == "JourneyPatternTimingLink":
            jid = elem.get("id")
            if jid:
                frm = elem.find(f".//{{{TXC_NS}}}From/{{{TXC_NS}}}StopPointRef")
                to = elem.find(f".//{{{TXC_NS}}}To/{{{TXC_NS}}}StopPointRef")
                if frm is not None and to is not None and frm.text and to.text:
                    jptl_pair[jid] = (frm.text, to.text)
            elem.clear()

        elif tag == "VehicleJourneyTimingLink":
            ref = _child_text(elem, "JourneyPatternTimingLinkRef")
            rt = _parse_duration_s(_child_text(elem, "RunTime"))
            if ref and rt:
                jptl_runtimes.setdefault(ref, []).append(rt)
            elem.clear()

    # Collapse per-JPTL runtime samples into one edge each.
    for jid, (a, b) in jptl_pair.items():
        samples = jptl_runtimes.get(jid)
        weight = int(statistics.median(samples)) if samples else DEFAULT_RUNTIME_S
        out.edges.append((a, b, out.line or "?", weight, "bus"))

    log.debug("TXC parsed: line=%r stops=%d edges=%d",
              out.line, len(out.stops), len(out.edges))
    return out


def _child_text(elem: ET.Element, local_name: str) -> str | None:
    """Find first direct child by local name and return its stripped text."""
    for child in elem:
        if _local(child.tag) == local_name and child.text:
            t = child.text.strip()
            if t:
                return t
    # Fallback: deep search (some schemas nest differently)
    found = elem.find(f".//{{{TXC_NS}}}{local_name}")
    if found is not None and found.text:
        t = found.text.strip()
        return t or None
    return None


def parse_many(streams: Iterable[Tuple[str, bytes]]) -> List[ParsedTxc]:
    """Parse multiple (filename, bytes) pairs. Failures are logged, not raised."""
    results: List[ParsedTxc] = []
    for name, blob in streams:
        try:
            parsed = parse_txc(blob)
            if parsed.edges:
                results.append(parsed)
                log.info("TXC %s: line=%r %d stops %d edges",
                         name, parsed.line, len(parsed.stops), len(parsed.edges))
        except Exception as exc:
            log.warning("TXC %s failed to parse: %s", name, exc)
    return results
