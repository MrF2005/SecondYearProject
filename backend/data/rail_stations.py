"""
Rail station reference data for the Lancashire/Blackpool/Preston region.
CRS codes as specified in the project brief (Appendix A).
Coordinates are approximate; prefer NaPTAN data where available for precision.
"""

RAIL_STATIONS = [
    # Blackpool lines
    {
        "crs": "BPN",
        "name": "Blackpool North",
        "tiploc": "BLKPLN",
        "locality": "Blackpool",
        "latitude": 53.8192,
        "longitude": -3.0508,
        "td_area": "M9",
    },
    {
        "crs": "LAY",
        "name": "Layton",
        "tiploc": "LAYTON",
        "locality": "Blackpool",
        "latitude": 53.8389,
        "longitude": -3.0219,
        "td_area": "M9",
    },
    {
        "crs": "PFY",
        "name": "Poulton-le-Fylde",
        "tiploc": "POULTNF",
        "locality": "Poulton-le-Fylde",
        "latitude": 53.8467,
        "longitude": -2.9947,
        "td_area": "M9",
    },
    {
        "crs": "BPS",
        "name": "Blackpool South",
        "tiploc": "BLKPLS",
        "locality": "Blackpool",
        "latitude": 53.8007,
        "longitude": -3.0531,
        "td_area": "M9",
    },
    {
        "crs": "BPB",
        "name": "Blackpool Pleasure Beach",
        "tiploc": "BLKPLPB",
        "locality": "Blackpool",
        "latitude": 53.7939,
        "longitude": -3.0553,
        "td_area": "M9",
    },
    {
        "crs": "SQU",
        "name": "Squires Gate",
        "tiploc": "SQRSGTE",
        "locality": "Blackpool",
        "latitude": 53.7757,
        "longitude": -3.0369,
        "td_area": "M9",
    },
    {
        "crs": "SAS",
        "name": "St Annes-on-the-Sea",
        "tiploc": "STANNOS",
        "locality": "St Annes-on-Sea",
        "latitude": 53.7552,
        "longitude": -3.0239,
        "td_area": "M9",
    },
    {
        "crs": "AFV",
        "name": "Ansdell & Fairhaven",
        "tiploc": "ANSDLLFH",
        "locality": "Lytham St Annes",
        "latitude": 53.7480,
        "longitude": -3.0011,
        "td_area": "M9",
    },
    {
        "crs": "LTM",
        "name": "Lytham",
        "tiploc": "LYTHAM",
        "locality": "Lytham",
        "latitude": 53.7431,
        "longitude": -2.9819,
        "td_area": "M9",
    },
    {
        "crs": "MOS",
        "name": "Moss Side",
        "tiploc": "MOSSSIDE",
        "locality": "Lytham St Annes",
        "latitude": 53.7333,
        "longitude": -2.9661,
        "td_area": "M9",
    },
    # Kirkham junction / Preston corridor
    {
        "crs": "KKM",
        "name": "Kirkham & Wesham",
        "tiploc": "KIRKHAM",
        "locality": "Kirkham",
        "latitude": 53.7786,
        "longitude": -2.8744,
        "td_area": "PX",
    },
    {
        "crs": "SLW",
        "name": "Salwick",
        "tiploc": "SALWICK",
        "locality": "Salwick",
        "latitude": 53.7831,
        "longitude": -2.8267,
        "td_area": "PX",
    },
    {
        "crs": "PRE",
        "name": "Preston",
        "tiploc": "PRESTON",
        "locality": "Preston",
        "latitude": 53.7574,
        "longitude": -2.7081,
        "td_area": "PX",
    },
    # Preston south
    {
        "crs": "LEY",
        "name": "Leyland",
        "tiploc": "LEYLAND",
        "locality": "Leyland",
        "latitude": 53.6961,
        "longitude": -2.6905,
        "td_area": "PX",
    },
    {
        "crs": "BMB",
        "name": "Bamber Bridge",
        "tiploc": "BAMBRBRG",
        "locality": "Bamber Bridge",
        "latitude": 53.7258,
        "longitude": -2.6602,
        "td_area": "PX",
    },
    # Lancaster / Morecambe / Carnforth
    {
        "crs": "LAN",
        "name": "Lancaster",
        "tiploc": "LANCSTR",
        "locality": "Lancaster",
        "latitude": 54.0487,
        "longitude": -2.8075,
        "td_area": "PX",
    },
    {
        "crs": "MCM",
        "name": "Morecambe",
        "tiploc": "MORECBE",
        "locality": "Morecambe",
        "latitude": 54.0737,
        "longitude": -2.8713,
        "td_area": "PX",
    },
    {
        "crs": "HHB",
        "name": "Heysham Harbour",
        "tiploc": "HYSHMHBR",
        "locality": "Heysham",
        "latitude": 54.0267,
        "longitude": -2.9124,
        "td_area": "PX",
    },
    {
        "crs": "CNF",
        "name": "Carnforth",
        "tiploc": "CARNFRTH",
        "locality": "Carnforth",
        "latitude": 54.1276,
        "longitude": -2.7721,
        "td_area": "PX",
    },
    {
        "crs": "SVR",
        "name": "Silverdale",
        "tiploc": "SLVRDAL",
        "locality": "Silverdale",
        "latitude": 54.1736,
        "longitude": -2.8265,
        "td_area": "PX",
    },
    {
        "crs": "BAR",
        "name": "Barrow-in-Furness",
        "tiploc": "BARRNF",
        "locality": "Barrow-in-Furness",
        "latitude": 54.1109,
        "longitude": -3.2283,
        "td_area": "PX",
    },
]


def get_station_by_crs(crs: str) -> dict:
    """Return station details for a given CRS code (case-insensitive)."""
    crs_upper = crs.upper()
    for station in RAIL_STATIONS:
        if station["crs"] == crs_upper:
            return station
    return None


def get_station_by_tiploc(tiploc: str) -> dict:
    """Return station details for a given TIPLOC code (case-insensitive)."""
    tiploc_upper = tiploc.upper()
    for station in RAIL_STATIONS:
        if station["tiploc"].upper() == tiploc_upper:
            return station
    return None


def get_stations_by_locality(locality: str) -> list:
    """Return all stations in a given locality (case-insensitive)."""
    return [s for s in RAIL_STATIONS if s["locality"].lower() == locality.lower()]


def get_all_crs_codes() -> list:
    """Return list of all CRS codes for stations in the region."""
    return [s["crs"] for s in RAIL_STATIONS]


def search_stations(query: str) -> list:
    """Search stations by name, CRS, TIPLOC, or locality."""
    q = query.lower().strip()
    return [
        s for s in RAIL_STATIONS
        if q in s["name"].lower()
        or q in s["crs"].lower()
        or q in s["tiploc"].lower()
        or q in s["locality"].lower()
    ]
