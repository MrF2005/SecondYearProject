"""
Parsers for rail reference data — CORPUS, SMART, delay codes.

These are loaded once on startup and cached long-term.
CORPUS: ~7MB JSON — location code cross-reference.
SMART:  ~7MB JSON — berth-to-location mapping for Train Describer.
Delay codes: small JSON file.
"""

from __future__ import annotations
import logging
from typing import Dict, List

from live_data.models import CorpusEntry, SmartEntry

log = logging.getLogger(__name__)


def parse_corpus(data: dict) -> Dict[str, CorpusEntry]:
    """
    Parse CORPUS JSON into a dict keyed by STANOX.

    The CORPUS data maps between STANOX, TIPLOC, CRS, NLC, and UIC codes.
    Returns a dict for O(1) lookups by STANOX (primary key for TRUST messages).
    Also builds secondary indices returned separately.

    Args:
        data: Raw JSON from /rail/corpus

    Returns:
        Dict mapping STANOX → CorpusEntry
    """
    entries: Dict[str, CorpusEntry] = {}

    # CORPUS is typically {"TIPLOCDATA": [...]} or a direct array
    records = data
    if isinstance(data, dict):
        records = data.get("TIPLOCDATA", data.get("tiplocdata", []))
        if not isinstance(records, list):
            records = list(data.values())[0] if data else []

    def _str(val):
        return str(val).strip() if val is not None else ""

    for rec in records:
        stanox = _str(rec.get("STANOX") or rec.get("stanox"))
        if not stanox:
            continue

        entry = CorpusEntry(
            stanox=stanox,
            tiploc=_str(rec.get("TIPLOC") or rec.get("tiploc")),
            crs=_str(rec.get("3ALPHA") or rec.get("3alpha")),
            nlc=_str(rec.get("NLC") or rec.get("nlc")),
            nlc_desc=_str(rec.get("NLCDESC") or rec.get("nlcdesc")),
            nlc_desc16=_str(rec.get("NLCDESC16") or rec.get("nlcdesc16")),
            uic=_str(rec.get("UIC") or rec.get("uic")),
        )
        entries[stanox] = entry

    log.info("Parsed %d CORPUS entries", len(entries))
    return entries


def build_corpus_indices(corpus: Dict[str, CorpusEntry]) -> dict:
    """
    Build secondary indices for CORPUS lookups.

    Returns:
        {
            "by_tiploc": {tiploc: CorpusEntry},
            "by_crs": {crs: CorpusEntry},
            "by_nlc": {nlc: CorpusEntry},
            "stanox_to_crs": {stanox: crs},
            "crs_to_stanox": {crs: stanox},
        }
    """
    by_tiploc = {}
    by_crs = {}
    by_nlc = {}
    stanox_to_crs = {}
    crs_to_stanox = {}

    for stanox, entry in corpus.items():
        if entry.tiploc:
            by_tiploc[entry.tiploc] = entry
        if entry.crs:
            by_crs[entry.crs] = entry
            stanox_to_crs[stanox] = entry.crs
            crs_to_stanox[entry.crs] = stanox
        if entry.nlc:
            by_nlc[entry.nlc] = entry

    return {
        "by_tiploc": by_tiploc,
        "by_crs": by_crs,
        "by_nlc": by_nlc,
        "stanox_to_crs": stanox_to_crs,
        "crs_to_stanox": crs_to_stanox,
    }


def parse_smart(data: dict) -> Dict[str, List[SmartEntry]]:
    """
    Parse SMART JSON into a dict keyed by TD area code.

    SMART maps Train Describer berth movements to station arrivals/departures.
    This is essential for converting TD C-class messages into meaningful
    location-based events.

    Args:
        data: Raw JSON from /rail/smart

    Returns:
        Dict mapping TD area code → list of SmartEntry
    """
    entries: Dict[str, List[SmartEntry]] = {}

    records = data
    if isinstance(data, dict):
        records = data.get("BERTHDATA", data.get("berthdata", []))
        if not isinstance(records, list):
            records = list(data.values())[0] if data else []

    for rec in records:
        td = (rec.get("TD") or rec.get("td") or "").strip()
        if not td:
            continue

        entry = SmartEntry(
            td=td,
            from_berth=(rec.get("FROMBERTH") or rec.get("fromberth") or "").strip(),
            to_berth=(rec.get("TOBERTH") or rec.get("toberth") or "").strip(),
            stanox=(rec.get("STANOX") or rec.get("stanox") or "").strip(),
            event=(rec.get("EVENT") or rec.get("event") or "").strip(),
            step_type=(rec.get("STEPTYPE") or rec.get("steptype") or "").strip(),
            platform=(rec.get("PLATFORM") or rec.get("platform") or "").strip(),
            berth_offset=int(rec.get("BERTHOFFSET") or rec.get("berthoffset") or 0),
            stanme=(rec.get("STANME") or rec.get("stanme") or "").strip(),
            from_line=(rec.get("FROMLINE") or rec.get("fromline") or "").strip(),
            to_line=(rec.get("TOLINE") or rec.get("toline") or "").strip(),
            route=(rec.get("ROUTE") or rec.get("route") or "").strip(),
            comment=(rec.get("COMMENT") or rec.get("comment") or "").strip(),
        )

        if td not in entries:
            entries[td] = []
        entries[td].append(entry)

    total = sum(len(v) for v in entries.values())
    log.info("Parsed %d SMART entries across %d TD areas", total, len(entries))
    return entries


def parse_delay_codes(data: dict | list) -> Dict[str, str]:
    """
    Parse delay attribution codes JSON.

    Args:
        data: Raw JSON from /rail/delay-codes.json

    Returns:
        Dict mapping delay code → description
    """
    codes = {}

    if isinstance(data, list):
        for item in data:
            code = item.get("code") or item.get("Code") or ""
            desc = item.get("description") or item.get("Description") or ""
            if code:
                codes[code] = desc
    elif isinstance(data, dict):
        for code, desc in data.items():
            codes[code] = desc if isinstance(desc, str) else str(desc)

    log.info("Parsed %d delay codes", len(codes))
    return codes
