export const LOCATIONS = [
    "Lancaster", "Preston", "Blackpool", "Lancaster University",
    "Preston Station", "Lancaster Bus Station", "Morecambe",
    "Lancaster Castle", "Preston City Centre", "Blackpool Tower"
];

export const LOCATION_COORDS = {
    "Lancaster": [54.047, -2.801],
    "Preston": [53.763, -2.703],
    "Blackpool": [53.817, -3.053],
    "Lancaster University": [54.005, -2.785],
    "Preston Station": [53.757, -2.708],
    "Lancaster Bus Station": [54.048, -2.799],
    "Morecambe": [54.069, -2.870],
    "Lancaster Castle": [54.049, -2.806],
    "Preston City Centre": [53.763, -2.703],
    "Blackpool Tower": [53.816, -3.055]
};

export const DEFAULT_COORDS = [
    [54.047, -2.801],
    [53.763, -2.703],
    [53.817, -3.053]
];

export const MAP_PAGES = ['home', 'plan', 'live-map'];

// Frontend rail CRS lookup; keep in sync with backend/live_data/config.py LOCATION_TO_CRS.
export const LOCATION_TO_CRS = {
    "lancaster": "LAN",
    "preston": "PRE",
    "blackpool": "BPN",
    "blackpool north": "BPN",
    "blackpool south": "BPS",
    "morecambe": "MOS",
    "carnforth": "CNF",
    "fleetwood": "PFY",
    "poulton-le-fylde": "PFY",
    "kirkham & wesham": "KKM",
    "leyland": "LEY",
    "layton": "LAY",
    "salwick": "SLW",
    "silverdale": "SVR",
    "barrow-in-furness": "BAR",
};
