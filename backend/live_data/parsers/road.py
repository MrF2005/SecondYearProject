"""
Parser for National Highways Variable Message Sign (VMS) data from /road/vms.
"""

from __future__ import annotations
import json
import logging
import xml.etree.ElementTree as ET
from typing import List, Optional

from live_data.models import RoadVMSMessage

log = logging.getLogger(__name__)


def parse_vms(raw: bytes | str) -> List[RoadVMSMessage]:
    """
    Parse road VMS response (JSON or XML).

    Args:
        raw: Raw response from /road/vms

    Returns:
        List of RoadVMSMessage objects
    """
    if isinstance(raw, bytes):
        text = raw.decode("utf-8", errors="replace")
    else:
        text = raw

    text = text.strip()

    if text.startswith(("{", "[")):
        return _parse_json_vms(text)
    if text.startswith("<"):
        return _parse_xml_vms(text)

    log.warning("Unknown VMS format (starts with: %r)", text[:50])
    return []


def _parse_json_vms(text: str) -> List[RoadVMSMessage]:
    """Parse JSON-format VMS data."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        log.warning("Failed to parse VMS JSON: %s", e)
        return []

    messages = []
    items = data if isinstance(data, list) else data.get("signs", data.get("vms", []))

    for item in items:
        if not isinstance(item, dict):
            continue

        msg_lines = item.get("message", item.get("lines", ""))
        if isinstance(msg_lines, str):
            msg_lines = [line.strip() for line in msg_lines.split("\n") if line.strip()]
        elif isinstance(msg_lines, list):
            msg_lines = [str(l).strip() for l in msg_lines if l]

        messages.append(RoadVMSMessage(
            sign_id=str(item.get("id", item.get("signId", ""))),
            description=item.get("description", item.get("location", "")),
            message_lines=msg_lines,
            latitude=_safe_float(item.get("latitude", item.get("lat"))),
            longitude=_safe_float(item.get("longitude", item.get("lon"))),
        ))

    log.debug("Parsed %d VMS messages (JSON)", len(messages))
    return messages


def _parse_xml_vms(text: str) -> List[RoadVMSMessage]:
    """Parse XML-format VMS data."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        log.warning("Failed to parse VMS XML: %s", e)
        return []

    messages = []
    for elem in root.iter():
        local = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if local not in ("sign", "vms", "VMS", "Sign"):
            continue

        msg_text = ""
        for child in elem.iter():
            cl = child.tag.split("}")[-1] if "}" in child.tag else child.tag
            if cl in ("message", "Message", "text", "Text") and child.text:
                msg_text = child.text.strip()

        messages.append(RoadVMSMessage(
            sign_id=elem.get("id", elem.get("signId", "")),
            description=_xml_text(elem, "description", "location") or "",
            message_lines=[l.strip() for l in msg_text.split("\n") if l.strip()],
            latitude=_safe_float(_xml_text(elem, "latitude", "lat")),
            longitude=_safe_float(_xml_text(elem, "longitude", "lon")),
        ))

    log.debug("Parsed %d VMS messages (XML)", len(messages))
    return messages


def _xml_text(elem: ET.Element, *tags: str) -> Optional[str]:
    for tag in tags:
        for child in elem.iter():
            local = child.tag.split("}")[-1] if "}" in child.tag else child.tag
            if local == tag and child.text:
                return child.text.strip()
    return None


def _safe_float(val) -> Optional[float]:
    if val is None:
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None
