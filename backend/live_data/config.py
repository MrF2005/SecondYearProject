"""
Feed configuration — URLs, polling intervals, operator codes, region bounds.

All endpoints are on http://transport.scc.lancs.ac.uk (requires campus/VPN).
"""

# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------
FEED_BASE_URL = "http://transport.scc.lancs.ac.uk"
STOMP_HOST = "transport.scc.lancs.ac.uk"
STOMP_PORT = 61613
STOMP_VHOST = "/"
STOMP_USER = "guest"
STOMP_PASS = "guest"

# ---------------------------------------------------------------------------
# HTTP Endpoints (appended to FEED_BASE_URL)
# ---------------------------------------------------------------------------
# NaPTAN / NPTG  (large static XML — fetch once, cache indefinitely)
NPTG_PATH = "/nptg/nptg.xml"              # 53 MB
NAPTAN_PATH = "/nptg/naptan.xml"           # 17 MB  (Lancashire)
NAPTAN_FULL_PATH = "/nptg/naptan-full.xml" # 548 MB (whole UK — avoid unless needed)

# National Highways
ROAD_VMS_PATH = "/road/vms"

# Weather
WEATHER_PATH = "/weather"                  # ?lat=54.05&lon=-2.80
WEATHER_ICON_PATH = "/weather/icons"       # /{icon_code}

# Buses (XXXX = National Operator Code)
BUS_TIMES_PATH = "/bus/times"              # /{noc}
BUS_LIVE_PATH = "/bus/live"                # /{noc}

# Rail — static/reference
RAIL_DEPARTURES_PATH = "/rail/departures"  # /{crs}
RAIL_FACILITIES_PATH = "/rail/facilities"  # /{crs}
RAIL_BPLAN_PATH = "/rail/bplan.txt"        # 89 MB tab-separated
RAIL_CORPUS_PATH = "/rail/corpus"          # 7 MB JSON
RAIL_SMART_PATH = "/rail/smart"            # 7 MB JSON
RAIL_DELAY_CODES_PATH = "/rail/delay-codes.json"
RAIL_SCHEDULE_PATH = "/rail/schedule"      # ~122 MB gzipped JSON
RAIL_TIMETABLE_PATH = "/rail/timetable"    # directory
RAIL_TRACK_MODEL_PATH = "/rail/track-model"  # directory

# ---------------------------------------------------------------------------
# STOMP Topics
# ---------------------------------------------------------------------------
TOPIC_TRUST = "/topic/TRAIN_MVT_ALL_TOC"   # TRUST train movement
TOPIC_TD = "/topic/TD_ALL_SIG_AREA"        # Train Describer (C+S class)
TOPIC_VSTP = "/topic/VSTP_ALL"             # Very Short-Term Planning
TOPIC_TSR = "/topic/TSR_ALL_ROUTE"         # Temporary Speed Restrictions

# ---------------------------------------------------------------------------
# Local Operators (National Operator Codes for bus feeds)
# ---------------------------------------------------------------------------
BUS_OPERATORS = {
    "ARCT": "Archway Travel",
    "BLAC": "Blackpool Transport",
    "KLCO": "Kirkby Lonsdale Coach Hire",
    "SCCU": "Stagecoach Cumbria & North Lancashire",
    "SCMY": "Stagecoach Merseyside & South Lancashire",
    "NUTT": "Transpora North West",
}

# ---------------------------------------------------------------------------
# Rail CRS Codes for the region
# ---------------------------------------------------------------------------
REGIONAL_CRS_CODES = [
    "BPN", "LAY", "PFY", "BPS", "BPB", "SQU", "SAS", "AFV", "LTM", "MOS",
    "KKM", "SLW", "PRE", "LAN", "CNF", "SVR", "BAR", "MCM", "HHB", "LEY", "BMB",
]

# ---------------------------------------------------------------------------
# Rail stations — single source of truth used by feed_routes, bus_routes,
# and the frontend LiveMapView (kept in sync manually).
# ---------------------------------------------------------------------------
RAIL_STATIONS = {
    "LAN": {"name": "Lancaster", "lat": 54.0478, "lon": -2.8055},
    "PRE": {"name": "Preston", "lat": 53.7570, "lon": -2.7084},
    "BPN": {"name": "Blackpool North", "lat": 53.8214, "lon": -3.0493},
    "MOS": {"name": "Morecambe", "lat": 54.0714, "lon": -2.8633},
    "CNF": {"name": "Carnforth", "lat": 54.1302, "lon": -2.7703},
    "BAR": {"name": "Barrow-in-Furness", "lat": 54.1116, "lon": -3.2271},
    "SLW": {"name": "Salwick", "lat": 53.8630, "lon": -2.6963},
    "BPS": {"name": "Blackpool South", "lat": 53.7880, "lon": -3.0484},
    "BPB": {"name": "Blackpool Pleasure Beach", "lat": 53.8124, "lon": -3.0474},
    "SQU": {"name": "Squires Gate", "lat": 53.7965, "lon": -3.0415},
    "SAS": {"name": "St Annes-on-the-Sea", "lat": 53.7508, "lon": -3.0256},
    "AFV": {"name": "Ansdell & Fairhaven", "lat": 53.7388, "lon": -2.9905},
    "LTM": {"name": "Lancaster (West)", "lat": 54.0549, "lon": -2.8468},
    "KKM": {"name": "Kirkham & Wesham", "lat": 53.8912, "lon": -2.6247},
    "PFY": {"name": "Poulton-le-Fylde", "lat": 53.9225, "lon": -3.0122},
    "MCM": {"name": "Morecambe (West)", "lat": 54.1757, "lon": -2.7710},
    "HHB": {"name": "Horwich", "lat": 53.6851, "lon": -2.6085},
    "LEY": {"name": "Leyland", "lat": 53.6895, "lon": -2.6833},
    "BMB": {"name": "Bamber Bridge", "lat": 53.7024, "lon": -2.4695},
    "LAY": {"name": "Layton", "lat": 53.8184, "lon": -3.0524},
    "SVR": {"name": "Silverdale", "lat": 53.8827, "lon": -2.7768},
}

# Reverse lookup: lowercase common name → CRS code. Built from RAIL_STATIONS
# so adding a station only needs one edit above.
LOCATION_TO_CRS = {v["name"].lower(): k for k, v in RAIL_STATIONS.items()}
# Legacy short names that don't match the canonical "name" field verbatim.
LOCATION_TO_CRS.update({
    "blackpool": "BPN",
    "fleetwood": "PFY",
})

# ---------------------------------------------------------------------------
# Train Describer area codes relevant to the region
# ---------------------------------------------------------------------------
REGIONAL_TD_AREAS = {"PX", "M9"}  # PX = Preston, M9 = Manchester ROC (Blackpool)

# ---------------------------------------------------------------------------
# STANOX area prefixes for North West region filtering
# ---------------------------------------------------------------------------
REGIONAL_STANOX_PREFIXES = {"30", "31", "77"}  # NW area codes

# ---------------------------------------------------------------------------
# Region Bounding Box (lat/lon) — Preston to Lancaster coastal region
# ---------------------------------------------------------------------------
REGION_BBOX = {
    "lat_min": 53.65,   # South of Preston
    "lat_max": 54.15,   # North of Lancaster/Carnforth
    "lon_min": -3.10,   # West coast (Blackpool/Fleetwood)
    "lon_max": -2.55,   # East (inland)
}

# ---------------------------------------------------------------------------
# Polling Intervals (seconds)
# ---------------------------------------------------------------------------
# Bus and rail pollers cycle through their feeds one at a time, so the
# interval here is the gap BETWEEN individual requests — not the per-feed
# refresh rate. With 6 operators at 10s apart, each operator refreshes
# once every 60s, which matches the upstream feed's update cadence and
# stays well under the 12 req/min cap the data provider enforces.
BUS_LIVE_POLL_INTERVAL = 10        # 10s between requests → 6 ops = 60s/op
RAIL_DEPARTURES_POLL_INTERVAL = 15 # 15s between requests → 21 stns ≈ 5m/stn
WEATHER_POLL_INTERVAL = 300        # Weather every 5 minutes
ROAD_VMS_POLL_INTERVAL = 60        # Road signs every 60s

# ---------------------------------------------------------------------------
# Cache TTLs (seconds)
# ---------------------------------------------------------------------------
# Each poller-written TTL must comfortably outlast the poller's full
# round-robin cycle, otherwise every entry expires before the next
# refresh lands and the store looks empty most of the time. The targets
# below sit at roughly 2x the cycle length so a single missed poll
# (transient network error, upstream hiccup) doesn't blank the store.
#   Bus cycle  = 6 operators * 10s = 60s  → TTL 120s
#   Rail cycle = 21 stations * 15s = 315s → TTL 600s
CACHE_TTL_REALTIME = 120           # Bus positions (poller-written)
CACHE_TTL_DEPARTURES = 600         # Departure boards (poller-written)
CACHE_TTL_TRAIN_STATE = 120        # TRUST-merged train state (STOMP-driven)
CACHE_TTL_ROAD_VMS = 180           # Road VMS snapshot (60s poll, 3x margin)
CACHE_TTL_WEATHER = 300            # Weather data
CACHE_TTL_REFERENCE = 86400        # CORPUS, SMART, delay codes (24h)
CACHE_TTL_STATIC = 604800          # NaPTAN, NPTG, BPLAN (7 days)

# ---------------------------------------------------------------------------
# HTTP Client Settings
# ---------------------------------------------------------------------------
HTTP_TIMEOUT = 30                  # Default request timeout (seconds)
HTTP_TIMEOUT_LARGE = 120           # For large files (BPLAN, NaPTAN, schedule)
HTTP_MAX_RETRIES = 3
HTTP_RETRY_BACKOFF = 0.5           # Exponential backoff base (seconds)
HTTP_POOL_CONNECTIONS = 10
HTTP_POOL_MAXSIZE = 20
