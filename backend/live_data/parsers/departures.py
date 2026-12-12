"""
Parser for rail departure board data from /rail/departures/{CRS}.

The response format is likely Darwin-style XML or JSON containing
service departure information for a station.
"""

from __future__ import annotations
import json
import logging
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional

from live_data.models import DepartureEntry

log = logging.getLogger(__name__)


def parse_rail_departures(raw: bytes | str,
                          station_crs: str) -> List[DepartureEntry]:
    """
    Parse a rail departure board response.

    Tries JSON first, then XML. The transport.scc.lancs.ac.uk server
    may return either format depending on the endpoint configuration.

    Args:
        raw: Raw response bytes or text
        station_crs: The station CRS code queried

    Returns:
        List of DepartureEntry objects
    """
    if isinstance(raw, bytes):
        text = raw.decode("utf-8", errors="replace")
    else:
        text = raw

    text = text.strip()

    # Try JSON first
    if text.startswith(("{", "[")):
        return _parse_json_departures(text, station_crs)

    # Try XML
    if text.startswith("<"):
        return _parse_xml_departures(text, station_crs)

    log.warning("Unknown departure format for %s (starts with: %r)",
                station_crs, text[:50])
    return []


def _parse_json_departures(text: str,
                           station_crs: str) -> List[DepartureEntry]:
    """Parse JSON-format departure board."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        log.warning("Failed to parse departures JSON for %s: %s", station_crs, e)
        return []

    entries = []

    # Handle various JSON structures
    services = _extract_services_json(data)

    for svc in services:
        entry = DepartureEntry(
            service_id=_get(svc, "serviceID", "rsid", "rid", "service_id", default=""),
            operator=_get(svc, "operator", "operatorName", "toc", default=""),
            operator_code=_get(svc, "operatorCode", "atocCode", "toc_id", default=""),
            destination=_get_destination(svc),
            scheduled_time=_get(svc, "std", "sta", "scheduled", "scheduledTime",
                               "gbtt_departure", default=""),
            expected_time=_get(svc, "etd", "eta", "expected", "expectedTime",
                              "expected_departure", default=None),
            platform=_get(svc, "platform", "plat", default=None),
            cancellation_reason=_get(svc, "cancelReason", "cancellation_reason",
                                     default=None),
            calling_points=_extract_calling_points(svc),
        )

        # Derive status
        if entry.cancellation_reason or _get(svc, "isCancelled", "cancelled"):
            entry.status = "cancelled"
        elif entry.expected_time and entry.scheduled_time:
            if entry.expected_time == entry.scheduled_time or \
               _get(svc, "etd") == "On time":
                entry.status = "on-time"
            else:
                entry.status = "delayed"
                entry.delay_mins = _calc_delay(entry.scheduled_time,
                                               entry.expected_time)

        entries.append(entry)

    log.debug("Parsed %d departures for %s (JSON)", len(entries), station_crs)
    return entries


def _parse_xml_departures(text: str,
                          station_crs: str) -> List[DepartureEntry]:
    """Parse XML-format departure board (Darwin-style)."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        log.warning("Failed to parse departures XML for %s: %s", station_crs, e)
        return []

    entries = []

    # Find service elements at any depth, handling namespaces
    for elem in root.iter():
        local = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if local not in ("service", "Service", "trainService",
                         "TrainService", "departure"):
            continue

        entry = DepartureEntry(
            service_id=_xml_text(elem, "serviceID", "rid", "rsid") or "",
            operator=_xml_text(elem, "operator", "operatorName") or "",
            operator_code=_xml_text(elem, "operatorCode", "atocCode") or "",
            destination=_xml_dest(elem),
            scheduled_time=_xml_text(elem, "std", "sta", "scheduledTime") or "",
            expected_time=_xml_text(elem, "etd", "eta", "expectedTime"),
            platform=_xml_text(elem, "platform"),
            cancellation_reason=_xml_text(elem, "cancelReason"),
        )

        if entry.cancellation_reason:
            entry.status = "cancelled"
        elif entry.expected_time == "On time":
            entry.status = "on-time"
            entry.expected_time = entry.scheduled_time
        elif entry.expected_time and entry.expected_time != entry.scheduled_time:
            entry.status = "delayed"
            entry.delay_mins = _calc_delay(entry.scheduled_time,
                                           entry.expected_time)

        entries.append(entry)

    log.debug("Parsed %d departures for %s (XML)", len(entries), station_crs)
    return entries


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _get(d: dict, *keys: str, default: Any = "") -> Any:
    """Try multiple keys in a dict, return first found."""
    for k in keys:
        if k in d:
            val = d[k]
            if val is not None:
                return val
    return default


def _get_destination(svc: dict) -> str:
    """Extract destination from various JSON structures."""
    # Direct string
    dest = _get(svc, "destination", "destinationName", default=None)
    if isinstance(dest, str):
        return dest
    # Nested object
    if isinstance(dest, dict):
        return dest.get("locationName", dest.get("name", ""))
    # Array of destinations
    if isinstance(dest, list) and dest:
        first = dest[0]
        if isinstance(first, dict):
            return first.get("locationName", first.get("name", ""))
        return str(first)
    return ""


def _extract_services_json(data: Any) -> list:
    """Extract the services list from various JSON wrappers."""
    if isinstance(data, list):
        return data

    # Try common wrapper keys
    for key in ("trainServices", "services", "departures", "GetBoardResult",
                "busServices", "ferryServices"):
        if key in data:
            val = data[key]
            if isinstance(val, list):
                return val
            if isinstance(val, dict):
                # Darwin wraps in another object
                for sub in ("service", "trainService"):
                    if sub in val:
                        return val[sub] if isinstance(val[sub], list) else [val[sub]]
                return [val]

    # Nested wrapper (e.g., GetDeparturesBoard)
    for key in data:
        if isinstance(data[key], dict) and "trainServices" in data[key]:
            return data[key]["trainServices"]

    return []


def _extract_calling_points(svc: dict) -> list:
    """Extract calling points from a service object."""
    points = []
    for key in ("subsequentCallingPoints", "callingPoints", "calling_points",
                "callingAt"):
        cp = svc.get(key)
        if cp:
            if isinstance(cp, list):
                for item in cp:
                    if isinstance(item, dict):
                        name = item.get("locationName", item.get("name", ""))
                        time = item.get("st", item.get("et", item.get("time", "")))
                        if name:
                            points.append({"name": name, "time": time})
                    elif isinstance(item, list):
                        for sub in item:
                            if isinstance(sub, dict):
                                name = sub.get("locationName", sub.get("name", ""))
                                time = sub.get("st", sub.get("et", ""))
                                if name:
                                    points.append({"name": name, "time": time})
            break
    return points


def _xml_text(elem: ET.Element, *tags: str) -> Optional[str]:
    """Find text of first matching child element."""
    for tag in tags:
        for child in elem.iter():
            local = child.tag.split("}")[-1] if "}" in child.tag else child.tag
            if local == tag and child.text:
                return child.text.strip()
    return None


def _xml_dest(elem: ET.Element) -> str:
    """Extract destination from XML service element."""
    for child in elem.iter():
        local = child.tag.split("}")[-1] if "}" in child.tag else child.tag
        if local in ("destination", "Destination"):
            # May have a nested locationName
            name = _xml_text(child, "locationName", "name")
            if name:
                return name
            if child.text:
                return child.text.strip()
    return ""


def _calc_delay(scheduled: str, expected: str) -> int:
    """Calculate delay in minutes from HH:MM strings."""
    try:
        sh, sm = map(int, scheduled.split(":"))
        eh, em = map(int, expected.split(":"))
        return (eh * 60 + em) - (sh * 60 + sm)
    except (ValueError, AttributeError):
        return 0
