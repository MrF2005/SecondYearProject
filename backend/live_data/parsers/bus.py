"""
Parser for bus live position data (SIRI-VM XML format).

Uses streaming iterparse to process each VehicleActivity as it closes,
clearing the element afterwards to keep memory flat on large operator
feeds. Each VehicleActivity / MonitoredVehicleJourney / VehicleLocation
is flattened into a {local_name: text} dict in a single subtree pass,
then fields are resolved via dict lookup rather than repeated find()
calls. Region filtering is applied during parsing to discard irrelevant
vehicles before constructing BusPosition objects.
"""

from __future__ import annotations
import io
import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Dict, List, Optional

from live_data.models import BusPosition
from live_data.config import REGION_BBOX

log = logging.getLogger(__name__)

# ISO 8601 duration regex. Matches the common PT[nH][nM][nS] subset used
# by SIRI Delay fields, with an optional leading "-" for early running.
# Fractional seconds are permitted (truncated to whole seconds to match
# the previous int(float(...)) behaviour).
_ISO_DURATION_RE = re.compile(
    r"^(-)?PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?$",
    re.IGNORECASE,
)

# SIRI-VM feeds often abbreviate terminus names to "Bus Station 7" / "Bus Stn 7"
# — which a user can mistake for "stop number 7". Expand to ", Stand 7" so the
# numbered bay is unambiguous. Only fires when a bare number follows the
# station word; "Bus Station Stand 7" and "Bus Station, Stand 7" are left alone.
_BUS_STATION_STAND_RE = re.compile(
    r"\b(Bus (?:Station|Stn))\s+(\d+)\b",
    re.IGNORECASE,
)


def _normalise_place_name(name: str) -> str:
    if not name:
        return name
    return _BUS_STATION_STAND_RE.sub(r"\1, Stand \2", name)


def _local_name(tag: str) -> str:
    """Strip XML namespace from a tag, returning its local name."""
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _flatten(elem: ET.Element) -> Dict[str, str]:
    """
    One-pass walk of elem's subtree, returning {local_name: text}.

    If the same local name appears more than once, the last occurrence
    wins. Text is stripped; empty / whitespace-only text is skipped so
    that callers doing a simple `dict.get(name)` see a missing key
    rather than an empty string.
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


def _float_or_none(val: Optional[str]) -> Optional[float]:
    if not val:
        return None
    try:
        return float(val)
    except ValueError:
        return None


def _in_region(lat: float, lon: float) -> bool:
    """Check if coordinates fall within the regional bounding box."""
    return (REGION_BBOX["lat_min"] <= lat <= REGION_BBOX["lat_max"] and
            REGION_BBOX["lon_min"] <= lon <= REGION_BBOX["lon_max"])


def parse_siri_vm(xml_bytes: bytes, operator_noc: str) -> List[BusPosition]:
    """
    Parse SIRI-VM XML response into BusPosition objects.

    Filters to vehicles within the regional bounding box.
    Uses iterparse for memory efficiency on large responses.

    Args:
        xml_bytes: Raw XML bytes from /bus/live/{NOC}
        operator_noc: The operator's National Operator Code

    Returns:
        List of BusPosition objects within the region
    """
    positions: List[BusPosition] = []
    found = False

    # We don't know up-front whether the feed carries the SIRI namespace,
    # so match by local name in the event loop rather than relying on
    # iterparse's `tag=` filter.
    source = io.BytesIO(xml_bytes)
    context = ET.iterparse(source, events=("end",))

    try:
        for _event, elem in context:
            if _local_name(elem.tag) != "VehicleActivity":
                continue

            found = True
            fields = _flatten(elem)

            lat = _float_or_none(fields.get("Latitude"))
            lon = _float_or_none(fields.get("Longitude"))
            if lat is None or lon is None:
                elem.clear()
                continue

            # Region filter — skip vehicles outside our area.
            if not _in_region(lat, lon):
                elem.clear()
                continue

            delay_text = fields.get("Delay")
            pos = BusPosition(
                operator_noc=operator_noc,
                vehicle_ref=fields.get("VehicleRef", ""),
                line_ref=fields.get("LineRef", ""),
                direction_ref=fields.get("DirectionRef", ""),
                published_line_name=fields.get("PublishedLineName", ""),
                destination_name=_normalise_place_name(
                    fields.get("DestinationName", "").replace("_", " ")
                ),
                origin_name=_normalise_place_name(
                    fields.get("OriginName", "").replace("_", " ")
                ),
                latitude=lat,
                longitude=lon,
                bearing=_float_or_none(fields.get("Bearing")),
                origin_ref=fields.get("OriginRef") or None,
                destination_ref=fields.get("DestinationRef") or None,
                block_ref=fields.get("BlockRef") or None,
                delay_seconds=_parse_delay(delay_text) if delay_text else None,
                occupancy=fields.get("Occupancy") or None,
                progress_status=fields.get("ProgressStatus") or None,
                aimed_departure_time=_parse_timestamp(fields.get("AimedDepartureTime", "")),
                expected_departure_time=_parse_timestamp(fields.get("ExpectedDepartureTime", "")),
            )

            pos.recorded_at = _parse_timestamp(fields.get("RecordedAtTime", ""))
            pos.valid_until = _parse_timestamp(fields.get("ValidUntilTime", ""))

            positions.append(pos)
            elem.clear()
    except ET.ParseError as e:
        log.warning("Failed to parse SIRI-VM XML for %s: %s", operator_noc, e)
        return positions

    if not found:
        log.debug("No VehicleActivity elements found for %s", operator_noc)

    log.debug("Parsed %d bus positions for %s (in region)", len(positions), operator_noc)
    return positions


def _parse_delay(delay_str: str) -> Optional[int]:
    """
    Parse an ISO 8601 duration (e.g., PT3M30S, -PT1M) to seconds.
    Positive = late, negative = early.

    Lenient: on malformed input, returns 0 rather than raising, matching
    the previous hand-rolled parser's contract.
    """
    if not delay_str:
        return None

    m = _ISO_DURATION_RE.match(delay_str.strip())
    if not m:
        return 0

    sign, hours, minutes, seconds = m.groups()
    total = 0
    if hours:
        total += int(hours) * 3600
    if minutes:
        total += int(minutes) * 60
    if seconds:
        total += int(float(seconds))

    return -total if sign else total


def _parse_timestamp(ts_str: str) -> Optional[int]:
    """
    Parse an ISO 8601 timestamp to Unix milliseconds.
    Returns None if unparseable.
    """
    if not ts_str:
        return None
    try:
        # Handle various ISO formats
        ts_str = ts_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(ts_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp() * 1000)
    except (ValueError, OSError):
        return None
