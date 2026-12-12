import os
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

# --- External API Base URLs ---
BUS_API_BASE = os.environ.get("BUS_API_BASE", "")
RAIL_API_BASE = os.environ.get("RAIL_API_BASE", "")
WEATHER_API_BASE = os.environ.get("WEATHER_API_BASE", "https://api.open-meteo.com/v1/forecast")
WEATHER_TIMEZONE = os.environ.get("WEATHER_TIMEZONE", "Europe/London")
WEATHER_DEFAULT_LOCATION = os.environ.get("WEATHER_DEFAULT_LOCATION", "Lancaster, UK")
WEATHER_DEFAULT_LAT = float(os.environ.get("WEATHER_DEFAULT_LAT", "54.0470"))
WEATHER_DEFAULT_LON = float(os.environ.get("WEATHER_DEFAULT_LON", "-2.8010"))
NAPTAN_API_BASE = "https://naptan.api.dft.gov.uk/v1"
HIGHWAYS_API_BASE = os.environ.get("HIGHWAYS_API_BASE", "")

# --- API Keys ---
WEATHER_API_KEY = os.environ.get("WEATHER_API_KEY", "")

# --- Cache TTLs (seconds) ---
WEATHER_CACHE_TTL = 300

# --- Account Module Settings ---
SESSION_TTL_SECONDS = int(os.environ.get("SESSION_TTL_SECONDS", "86400"))
PASSWORD_MIN_LENGTH = int(os.environ.get("PASSWORD_MIN_LENGTH", "12"))
MAX_SAVED_JOURNEYS = int(os.environ.get("MAX_SAVED_JOURNEYS", "20"))

# --- CORS Allowed Origins ---
CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://192.168.23.169:5173",
]
