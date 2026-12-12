"""
Weather service — fetches weather from Open-Meteo.
Results are cached in-memory for WEATHER_CACHE_TTL seconds.
"""

from cachetools import TTLCache
import requests
from requests import RequestException

import config

# Bounded in-memory cache: evicts least-recently-used entries when full,
# and automatically expires entries after WEATHER_CACHE_TTL seconds.
_cache = TTLCache(maxsize=256, ttl=config.WEATHER_CACHE_TTL)
_forecast_cache = TTLCache(maxsize=256, ttl=config.WEATHER_CACHE_TTL)


def _to_kmh(value: float) -> int:
    return round(float(value))


_WEATHER_CODE_MAP = {
    0: ("Clear", "Clear sky"),
    1: ("Cloudy", "Mainly clear"),
    2: ("Cloudy", "Partly cloudy"),
    3: ("Cloudy", "Overcast"),
    45: ("Fog", "Fog"),
    48: ("Fog", "Depositing rime fog"),
    51: ("Drizzle", "Light drizzle"),
    53: ("Drizzle", "Moderate drizzle"),
    55: ("Drizzle", "Dense drizzle"),
    61: ("Rain", "Slight rain"),
    63: ("Rain", "Moderate rain"),
    65: ("Rain", "Heavy rain"),
    71: ("Snow", "Slight snow fall"),
    73: ("Snow", "Moderate snow fall"),
    75: ("Snow", "Heavy snow fall"),
    80: ("Rain", "Rain showers"),
    81: ("Rain", "Moderate rain showers"),
    82: ("Storm", "Violent rain showers"),
    95: ("Storm", "Thunderstorm"),
}


def _weather_label(code: int) -> tuple[str, str]:
    return _WEATHER_CODE_MAP.get(int(code), ("Unknown", "Unknown conditions"))


def normalise_weather_payload(raw: dict, location: str = "Lancaster") -> dict:
    """Return a frontend-safe weather payload from Open-Meteo response."""
    current = raw.get("current", {})
    code = int(current.get("weather_code", -1))
    condition, description = _weather_label(code)

    return {
        "temp": round(current.get("temperature_2m", 0)),
        "feels_like": round(current.get("apparent_temperature", current.get("temperature_2m", 0))),
        "condition": condition,
        "description": description,
        "humidity": current.get("relative_humidity_2m"),
        "wind_speed": _to_kmh(current.get("wind_speed_10m", 0)),
        "icon": None,
        "location": location,
        "source": "open-meteo",
    }


def normalise_forecast_payload(raw: dict, days: int = 5) -> dict:
    """Return a compact day-level forecast payload from Open-Meteo daily data."""
    daily = raw.get("daily", {})
    dates = daily.get("time", [])
    temp_max = daily.get("temperature_2m_max", [])
    temp_min = daily.get("temperature_2m_min", [])
    weather_code = daily.get("weather_code", [])

    compact = []
    limit = min(days, len(dates), len(temp_max), len(temp_min))
    for i in range(limit):
        code = int(weather_code[i]) if i < len(weather_code) else -1
        condition, description = _weather_label(code)
        compact.append({
            "date": dates[i],
            "temp": round((float(temp_max[i]) + float(temp_min[i])) / 2),
            "temp_min": round(float(temp_min[i])),
            "temp_max": round(float(temp_max[i])),
            "condition": condition,
            "description": description,
            "icon": None,
            "humidity": None,
            "wind_speed": None,
            "pop": None,
        })

    return {
        "location": "Lancaster",
        "forecast": compact,
        "source": "open-meteo",
    }


def get_weather(lat: float, lon: float) -> dict:
    """Return current weather conditions for the given coordinates."""
    cache_key = (round(lat, 2), round(lon, 2))

    cached = _cache.get(cache_key)
    if cached:
        return cached

    url = config.WEATHER_API_BASE
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m",
        "timezone": config.WEATHER_TIMEZONE,
    }

    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        raw = resp.json()
        data = normalise_weather_payload(raw, location=config.WEATHER_DEFAULT_LOCATION)
    except (RequestException, KeyError, IndexError, TypeError, ValueError) as e:
        raise RuntimeError("Failed to fetch weather from upstream API") from e

    _cache[cache_key] = data
    return data


def get_forecast(lat: float, lon: float, days: int = 5) -> dict:
    """Return 5-day weather forecast for the given coordinates."""
    cache_key = (round(lat, 2), round(lon, 2), int(days))
    cached = _forecast_cache.get(cache_key)
    if cached:
        return cached

    url = config.WEATHER_API_BASE
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "temperature_2m_max,temperature_2m_min,weather_code",
        "timezone": config.WEATHER_TIMEZONE,
        "forecast_days": days,
    }

    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        raw = resp.json()
        data = normalise_forecast_payload(raw, days=days)
        data["location"] = config.WEATHER_DEFAULT_LOCATION
    except (RequestException, KeyError, IndexError, TypeError, ValueError) as e:
        raise RuntimeError("Failed to fetch weather forecast from upstream API") from e

    _forecast_cache[cache_key] = data
    return data
