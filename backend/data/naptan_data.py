"""
NaPTAN data for Lancaster area stops and rail stations.
Based on UK National Public Transport Access Node (NaPTAN) dataset structure.
"""

NAPTAN_STOPS = [
    # Lancaster Bus Stops
    {
        "atco_code": "3500LAC01",
        "common_name": "Lancaster Bus Station",
        "locality": "Lancaster",
        "town": "Lancaster",
        "stop_type": "bus",
        "latitude": 54.04792,
        "longitude": -2.79938,
        "descriptors": ["Main Entrance", "East Entrance"],
        "accessibility": {"wheelchair": True, "audio": True, "visual": True}
    },
    {
        "atco_code": "3500LAC02",
        "common_name": "Castle Hill",
        "locality": "Lancaster",
        "town": "Lancaster",
        "stop_type": "bus",
        "latitude": 54.04924,
        "longitude": -2.80624,
        "descriptors": ["City Centre"],
        "accessibility": {"wheelchair": True, "audio": False, "visual": True}
    },
    {
        "atco_code": "3500LAC03",
        "common_name": "Market Square",
        "locality": "Lancaster",
        "town": "Lancaster",
        "stop_type": "bus",
        "latitude": 54.04737,
        "longitude": -2.80156,
        "descriptors": ["Town Centre"],
        "accessibility": {"wheelchair": True, "audio": True, "visual": True}
    },
    {
        "atco_code": "3500LAC04",
        "common_name": "Penny Street",
        "locality": "Lancaster",
        "town": "Lancaster",
        "stop_type": "bus",
        "latitude": 54.04589,
        "longitude": -2.80458,
        "descriptors": ["North Bound"],
        "accessibility": {"wheelchair": False, "audio": False, "visual": True}
    },
    {
        "atco_code": "3500LAC05",
        "common_name": "St Leonards Gate",
        "locality": "Lancaster",
        "town": "Lancaster",
        "stop_type": "bus",
        "latitude": 54.04156,
        "longitude": -2.80329,
        "descriptors": ["South Bound"],
        "accessibility": {"wheelchair": True, "audio": True, "visual": True}
    },
    {
        "atco_code": "3500LAC06",
        "common_name": "Moorlands Avenue",
        "locality": "Lancaster",
        "town": "Lancaster",
        "stop_type": "bus",
        "latitude": 54.05234,
        "longitude": -2.78945,
        "descriptors": ["Bus Stop"],
        "accessibility": {"wheelchair": False, "audio": False, "visual": False}
    },
    {
        "atco_code": "3500LAC07",
        "common_name": "University Gate",
        "locality": "Lancaster University",
        "town": "Lancaster",
        "stop_type": "bus",
        "latitude": 54.00481,
        "longitude": -2.78542,
        "descriptors": ["Main Campus"],
        "accessibility": {"wheelchair": True, "audio": True, "visual": True}
    },
    {
        "atco_code": "3500LAC08",
        "common_name": "Morecambe Road",
        "locality": "Morecambe",
        "town": "Morecambe",
        "stop_type": "bus",
        "latitude": 54.06934,
        "longitude": -2.87043,
        "descriptors": ["Seafront"],
        "accessibility": {"wheelchair": True, "audio": False, "visual": True}
    },
    {
        "atco_code": "3500LAC09",
        "common_name": "Central Drive",
        "locality": "Morecambe",
        "town": "Morecambe",
        "stop_type": "bus",
        "latitude": 54.06789,
        "longitude": -2.86512,
        "descriptors": ["Town Centre"],
        "accessibility": {"wheelchair": True, "audio": True, "visual": True}
    },
    {
        "atco_code": "3500LAC10",
        "common_name": "Queen Street",
        "locality": "Lancaster",
        "town": "Lancaster",
        "stop_type": "bus",
        "latitude": 54.04621,
        "longitude": -2.80734,
        "descriptors": ["East Stop"],
        "accessibility": {"wheelchair": False, "audio": False, "visual": True}
    },
    # Preston Bus Stops
    {
        "atco_code": "3500PRS01",
        "common_name": "Preston Bus Station",
        "locality": "Preston",
        "town": "Preston",
        "stop_type": "bus",
        "latitude": 53.75734,
        "longitude": -2.70832,
        "descriptors": ["Main Entrance", "Coach Station"],
        "accessibility": {"wheelchair": True, "audio": True, "visual": True}
    },
    {
        "atco_code": "3500PRS02",
        "common_name": "Market Street",
        "locality": "Preston",
        "town": "Preston",
        "stop_type": "bus",
        "latitude": 53.75621,
        "longitude": -2.70456,
        "descriptors": ["City Centre"],
        "accessibility": {"wheelchair": True, "audio": True, "visual": True}
    },
    {
        "atco_code": "3500PRS03",
        "common_name": "Church Street",
        "locality": "Preston",
        "town": "Preston",
        "stop_type": "bus",
        "latitude": 53.75812,
        "longitude": -2.70289,
        "descriptors": ["Shopping Centre"],
        "accessibility": {"wheelchair": True, "audio": False, "visual": True}
    },
    {
        "atco_code": "3500PRS04",
        "common_name": "Friargate",
        "locality": "Preston",
        "town": "Preston",
        "stop_type": "bus",
        "latitude": 53.75439,
        "longitude": -2.70612,
        "descriptors": ["South"],
        "accessibility": {"wheelchair": False, "audio": False, "visual": True}
    },
    # Blackpool Bus Stops
    {
        "atco_code": "3500BLK01",
        "common_name": "Blackpool Coach Station",
        "locality": "Blackpool",
        "town": "Blackpool",
        "stop_type": "bus",
        "latitude": 53.81734,
        "longitude": -3.05328,
        "descriptors": ["Main Terminal"],
        "accessibility": {"wheelchair": True, "audio": True, "visual": True}
    },
    {
        "atco_code": "3500BLK02",
        "common_name": "Promenade",
        "locality": "Blackpool",
        "town": "Blackpool",
        "stop_type": "bus",
        "latitude": 53.81456,
        "longitude": -3.05689,
        "descriptors": ["Seafront"],
        "accessibility": {"wheelchair": True, "audio": True, "visual": True}
    },
    # Rail Stations (as reference)
    {
        "atco_code": "9100LAN",
        "common_name": "Lancaster Railway Station",
        "locality": "Lancaster",
        "town": "Lancaster",
        "stop_type": "train",
        "latitude": 54.04784,
        "longitude": -2.80545,
        "descriptors": ["Main Entrance", "East Entrance"],
        "accessibility": {"wheelchair": True, "audio": True, "visual": True},
        "crs": "LAN"
    },
    {
        "atco_code": "9100PRE",
        "common_name": "Preston Railway Station",
        "locality": "Preston",
        "town": "Preston",
        "stop_type": "train",
        "latitude": 53.75743,
        "longitude": -2.70812,
        "descriptors": ["Main Station"],
        "accessibility": {"wheelchair": True, "audio": True, "visual": True},
        "crs": "PRE"
    },
]


def search_stops(query: str, stop_type: str = None, locality: str = None) -> list:
    """
    Search NaPTAN stops by name, locality, or stop type.
    
    Args:
        query: Search string (e.g., "lancaster", "bus station")
        stop_type: Filter by type ('bus' or 'train'), optional
        locality: Filter by locality, optional
    
    Returns:
        List of matching stops with full details
    """
    query_lower = query.lower().strip()
    results = []
    
    for stop in NAPTAN_STOPS:
        # Apply stop type filter if specified
        if stop_type and stop['stop_type'] != stop_type:
            continue
        
        # Apply locality filter if specified
        if locality and stop['locality'].lower() != locality.lower():
            continue
        
        # Search in common_name, locality, town
        if (query_lower in stop['common_name'].lower() or
            query_lower in stop['locality'].lower() or
            query_lower in stop['town'].lower() or
            query_lower in stop['atco_code'].lower()):
            results.append(stop)
    
    return results


def get_stop_by_atco(atco_code: str) -> dict:
    """Get stop details by ATCO code."""
    atco_upper = atco_code.upper()
    for stop in NAPTAN_STOPS:
        if stop['atco_code'] == atco_upper:
            return stop
    return None


def get_stops_by_locality(locality: str) -> list:
    """Get all stops in a specific locality."""
    return [s for s in NAPTAN_STOPS if s['locality'].lower() == locality.lower()]


def get_all_localities() -> list:
    """Get list of all unique localities."""
    localities = set()
    for stop in NAPTAN_STOPS:
        localities.add(stop['locality'])
    return sorted(list(localities))
