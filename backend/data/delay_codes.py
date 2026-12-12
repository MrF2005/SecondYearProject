"""
Delay Attribution code prefixes used in TRUST 0002 (Train Cancellation) messages.
The canx_reason_code field contains a two-character code; the first character
identifies the classification category below.

Full individual code descriptions are available from the live feed:
    /rail/delay-codes.json
"""

DELAY_CODE_PREFIXES = [
    {
        "prefix": "A",
        "classification": "Freight Terminal Operations Causes",
        "responsible_party": "freight_terminal",
    },
    {
        "prefix": "D",
        "classification": "Holding Codes",
        "responsible_party": "holding",
    },
    {
        "prefix": "F",
        "classification": "Freight Operating Causes",
        "responsible_party": "freight_operator",
    },
    {
        "prefix": "I",
        "classification": "Infrastructure Causes",
        "responsible_party": "network_rail",
    },
    {
        "prefix": "J",
        "classification": "Infrastructure Causes",
        "responsible_party": "network_rail",
    },
    {
        "prefix": "M",
        "classification": "Mechanical or Fleet Engineer Causes",
        "responsible_party": "toc",
    },
    {
        "prefix": "N",
        "classification": "Mechanical or Fleet Engineer Causes",
        "responsible_party": "toc",
    },
    {
        "prefix": "O",
        "classification": "Network Rail Operating Causes",
        "responsible_party": "network_rail",
    },
    {
        "prefix": "P",
        "classification": "Planned or Excluded Delays or Cancellations",
        "responsible_party": "planned",
    },
    {
        "prefix": "Q",
        "classification": "Network Rail Non-Operating Causes",
        "responsible_party": "network_rail",
    },
    {
        "prefix": "R",
        "classification": "Station Operating Causes",
        "responsible_party": "station",
    },
    {
        "prefix": "T",
        "classification": "Passenger Operating Causes",
        "responsible_party": "toc",
    },
    {
        "prefix": "V",
        "classification": "External Events – TOC Responsibility",
        "responsible_party": "toc_external",
    },
    {
        "prefix": "X",
        "classification": "External Events – Network Rail Responsibility",
        "responsible_party": "nr_external",
    },
    {
        "prefix": "Y",
        "classification": "Reactionary Delays",
        "responsible_party": "reactionary",
    },
    {
        "prefix": "Z",
        "classification": "Unexplained Delays and Cancellations",
        "responsible_party": "unknown",
    },
]

# Cancellation types found in canx_type field of 0002 messages
CANCELLATION_TYPES = [
    "ON CALL",
    "AT ORIGIN",
    "EN ROUTE",
    "OUT OF PLAN",
]


def get_prefix_info(reason_code: str) -> dict:
    """
    Look up the delay category for a given reason code.

    Args:
        reason_code: Two-character delay code (e.g. 'YI', 'TH')

    Returns:
        Prefix entry dict, or None if not found.
    """
    if not reason_code:
        return None
    prefix = reason_code[0].upper()
    for entry in DELAY_CODE_PREFIXES:
        if entry["prefix"] == prefix:
            return entry
    return None


def get_classification(reason_code: str) -> str:
    """Return the human-readable classification string for a reason code."""
    info = get_prefix_info(reason_code)
    return info["classification"] if info else "Unknown"


def get_responsible_party(reason_code: str) -> str:
    """Return the responsible party key for a reason code."""
    info = get_prefix_info(reason_code)
    return info["responsible_party"] if info else "unknown"
