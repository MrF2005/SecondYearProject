"""
Streaming parser for NaPTAN XML (17MB for Lancashire, 548MB for full UK).

Uses iterparse to process the file incrementally without loading the
entire DOM into memory. For each StopPoint we do a single subtree pass
into a {local_name: text} dict and then resolve fields by dict lookup,
rather than re-walking the subtree once per field. Extracts stop points
with coordinates, stop types, and rail-specific annotations
(TIPLOC, CRS codes).
"""

from __future__ import annotations
import io
import logging
import xml.etree.ElementTree as ET
from typing import Dict, Optional

from live_data.config import REGION_BBOX

log = logging.getLogger(__name__)


def _local_name(tag: str) -> str:
    """Strip XML namespace from a tag, returning its local name."""
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _flatten(elem: ET.Element) -> Dict[str, str]:
    """
    One-pass walk of elem's full subtree, returning {local_name: text}.

    Walks descendants (not just direct children) because NaPTAN nests
    coordinates inside Translation elements and similar wrappers. If the
    same local name appears multiple times in the subtree, the last one
    wins — matching the previous `_find_text` short-circuit on the first
    textful match closely enough for the fields this parser extracts
    (which are all either unique per StopPoint or nested one level deep
    inside Place/Translation wrappers with no conflicting siblings).
    """
    out: Dict[str, str] = {}
    for child in elem.iter():
        text = child.text
        if text is None:
            continue
        stripped = text.strip()
        if not stripped:
            continue
        out[_local_name(child.tag)] = stripped
    return out


def parse_naptan_xml(source: bytes | io.BytesIO,
                     filter_region: bool = True) -> Dict[str, dict]:
    """
    Stream-parse NaPTAN XML into a dict of stop points keyed by AtcoCode.

    Uses iterparse to handle large files (17-548MB) without excessive memory.

    Args:
        source: Raw XML bytes or BytesIO buffer
        filter_region: If True, only include stops within REGION_BBOX

    Returns:
        Dict mapping AtcoCode → stop info dict
    """
    stops = {}

    if isinstance(source, bytes):
        source = io.BytesIO(source)

    context = ET.iterparse(source, events=("end",))
    count = 0
    skipped = 0

    for event, elem in context:
        if _local_name(elem.tag) != "StopPoint":
            continue

        count += 1
        stop = _extract_stop_point(elem)

        if stop is None:
            skipped += 1
            elem.clear()
            continue

        # Region filter
        if filter_region:
            lat = stop.get("latitude")
            lon = stop.get("longitude")
            if lat is not None and lon is not None:
                if not (REGION_BBOX["lat_min"] <= lat <= REGION_BBOX["lat_max"] and
                        REGION_BBOX["lon_min"] <= lon <= REGION_BBOX["lon_max"]):
                    skipped += 1
                    elem.clear()
                    continue

        atco = stop.get("atco_code", "")
        if atco:
            stops[atco] = stop

        # Free memory for processed elements
        elem.clear()

    log.info("Parsed NaPTAN: %d stops kept, %d skipped, %d total",
             len(stops), skipped, count)
    return stops


def _extract_stop_point(elem: ET.Element) -> Optional[dict]:
    """Extract a stop point's key fields from its XML element."""
    fields = _flatten(elem)

    atco = fields.get("AtcoCode")
    if not atco:
        return None

    stop = {
        "atco_code": atco,
        "common_name": fields.get("CommonName", ""),
        "street": fields.get("Street", ""),
        "indicator": fields.get("Indicator", ""),
        "landmark": fields.get("Landmark", ""),
        "town": fields.get("Town", ""),
        "suburb": fields.get("Suburb", ""),
        "locality_ref": fields.get("NptgLocalityRef", ""),
        "stop_type": fields.get("StopType", ""),
        "admin_area_ref": fields.get("AdministrativeAreaRef", ""),
    }

    # Coordinates — may sit inside a Translation element, which _flatten
    # sees because it walks the full subtree.
    lat = fields.get("Latitude")
    lon = fields.get("Longitude")
    easting = fields.get("Easting")
    northing = fields.get("Northing")

    if lat and lon:
        try:
            stop["latitude"] = float(lat)
            stop["longitude"] = float(lon)
        except ValueError:
            pass

    if easting and northing:
        try:
            stop["easting"] = int(easting)
            stop["northing"] = int(northing)
        except ValueError:
            pass

    # Rail-specific: TIPLOC and CRS from AnnotatedRailRef
    tiploc = fields.get("TiplocRef")
    crs = fields.get("CrsRef")
    if tiploc:
        stop["tiploc"] = tiploc
    if crs:
        stop["crs"] = crs

    # Stop area
    stop_area = fields.get("StopAreaRef")
    if stop_area:
        stop["stop_area_ref"] = stop_area

    return stop
