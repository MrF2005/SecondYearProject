"""
Parser for weather data from /weather?lat=X&lon=Y.

The transport server proxies weather data (likely OpenWeatherMap format)
with location binning due to upstream API rate limits.
"""

from __future__ import annotations
import logging
from typing import Optional

from live_data.models import WeatherData

log = logging.getLogger(__name__)


def parse_weather(data: dict, lat: float, lon: float) -> Optional[WeatherData]:
    """
    Parse weather JSON response into WeatherData.

    Handles both direct OpenWeatherMap format and any wrapper the
    transport server may add.

    Args:
        data: Raw JSON response dict
        lat: Requested latitude
        lon: Requested longitude

    Returns:
        WeatherData or None if parsing fails
    """
    try:
        # Server wraps OWM payload: {"in_bounds":..., "bin":..., "weather": {...}}
        if isinstance(data.get("weather"), dict):
            data = data["weather"]

        main = data.get("main", {})
        weather_list = data.get("weather", [])
        wind = data.get("wind", {})
        weather_info = weather_list[0] if weather_list else {}

        return WeatherData(
            latitude=lat,
            longitude=lon,
            temperature=main.get("temp", 0),
            feels_like=main.get("feels_like", 0),
            humidity=main.get("humidity", 0),
            description=weather_info.get("description", ""),
            icon=weather_info.get("icon", ""),
            wind_speed=wind.get("speed", 0),
            wind_direction=wind.get("deg", 0),
            visibility=data.get("visibility"),
            pressure=main.get("pressure"),
            timestamp=data.get("dt"),
        )
    except (KeyError, IndexError, TypeError) as e:
        log.warning("Failed to parse weather data: %s", e)
        return None
