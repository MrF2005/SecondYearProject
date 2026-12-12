"""
Bus operator data for the Lancashire/Blackpool/Preston region.
National Operator Codes (NOC) as defined in the BODS/Traveline dataset.
"""

BUS_OPERATORS = [
    {
        "noc": "ARCT",
        "name": "Archway Travel",
        "region": "Lancashire",
        "services": ["bus"],
        "website": "https://archwaytravel.co.uk",
    },
    {
        "noc": "BLAC",
        "name": "Blackpool Transport",
        "region": "Blackpool",
        "services": ["bus", "tram"],
        "website": "https://www.blackpooltransport.com",
    },
    {
        "noc": "KLCO",
        "name": "Kirkby Lonsdale Coach Hire",
        "region": "Lancashire",
        "services": ["bus", "coach"],
        "website": None,
    },
    {
        "noc": "SCCU",
        "name": "Stagecoach Cumbria & North Lancashire",
        "region": "Cumbria / North Lancashire",
        "services": ["bus"],
        "website": "https://www.stagecoachbus.com",
    },
    {
        "noc": "SCMY",
        "name": "Stagecoach Merseyside & South Lancashire",
        "region": "Merseyside / South Lancashire",
        "services": ["bus"],
        "website": "https://www.stagecoachbus.com",
    },
    {
        "noc": "NUTT",
        "name": "Transpora North West",
        "region": "Lancashire",
        "services": ["bus"],
        "notes": "Formerly Nuttall's Coaches Ltd.",
        "website": None,
    },
]


def get_operator_by_noc(noc: str) -> dict:
    """Return operator details for a given NOC code (case-insensitive)."""
    noc_upper = noc.upper()
    for op in BUS_OPERATORS:
        if op["noc"] == noc_upper:
            return op
    return None


def get_operators_by_service(service_type: str) -> list:
    """Return all operators that run a given service type, e.g. 'tram', 'bus'."""
    return [op for op in BUS_OPERATORS if service_type.lower() in op["services"]]


def get_all_noc_codes() -> list:
    """Return a list of all NOC codes for operators in the region."""
    return [op["noc"] for op in BUS_OPERATORS]
