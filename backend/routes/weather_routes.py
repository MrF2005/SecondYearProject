import logging

from flask import Blueprint, request, jsonify, current_app
import config
from extensions import limiter
from services import weather_service

logger = logging.getLogger(__name__)

weather_bp = Blueprint('weather', __name__)


def _valid_coords(lat: float, lon: float) -> bool:
    return -90 <= lat <= 90 and -180 <= lon <= 180


def _normalise_cached_weather(cached: dict) -> dict:
    """Normalize weather payload from feed store into frontend schema."""
    if "temp" in cached and "feels_like" in cached:
        return {
            **cached,
            "source": cached.get("source", "cache"),
        }

    temp = cached.get("temperature")
    feels_like = cached.get("feels_like")
    description = (cached.get("description") or "").strip()
    condition = description.split(" ")[0].capitalize() if description else "Unknown"

    return {
        "temp": round(temp) if temp is not None else None,
        "feels_like": round(feels_like) if feels_like is not None else None,
        "condition": condition,
        "description": description.capitalize() if description else "",
        "humidity": cached.get("humidity"),
        "wind_speed": round(float(cached.get("wind_speed", 0)) * 3.6),
        "icon": cached.get("icon"),
        "location": cached.get("name") or cached.get("location") or "",
        "source": "feed-cache",
    }


@weather_bp.route('/api/weather', methods=['GET'])
@limiter.limit("30 per minute")
def weather():
    lat = request.args.get('lat', default=config.WEATHER_DEFAULT_LAT, type=float)
    lon = request.args.get('lon', default=config.WEATHER_DEFAULT_LON, type=float)

    if not _valid_coords(lat, lon):
        return jsonify({'error': 'lat must be [-90, 90] and lon must be [-180, 180]'}), 400

    # Try the transport feed store first (populated by WeatherPoller)
    try:
        store = current_app.config["FEED_MANAGER"].store
        cached = store.get_weather(lat, lon)
        if cached:
            return jsonify(_normalise_cached_weather(cached))
    except Exception:
        pass

    # Fall back to direct OpenWeatherMap call
    try:
        data = weather_service.get_weather(lat, lon)
        return jsonify(data)
    except RuntimeError as e:
        logger.warning("Weather RuntimeError: %s", e)
        return jsonify({'error': 'Weather service is temporarily unavailable'}), 503
    except Exception:
        logger.exception("Unexpected error fetching weather data")
        return jsonify({'error': 'Failed to fetch weather data'}), 502


@weather_bp.route('/api/weather/forecast', methods=['GET'])
@limiter.limit("30 per minute")
def weather_forecast():
    lat = request.args.get('lat', default=config.WEATHER_DEFAULT_LAT, type=float)
    lon = request.args.get('lon', default=config.WEATHER_DEFAULT_LON, type=float)
    days = request.args.get('days', default=5, type=int)

    if not _valid_coords(lat, lon):
        return jsonify({'error': 'lat must be [-90, 90] and lon must be [-180, 180]'}), 400

    if days < 1 or days > 7:
        return jsonify({'error': 'days must be between 1 and 7'}), 400

    try:
        data = weather_service.get_forecast(lat, lon, days=days)
        return jsonify(data)
    except RuntimeError as e:
        logger.warning("Weather forecast RuntimeError: %s", e)
        return jsonify({'error': 'Weather forecast service is temporarily unavailable'}), 503
    except Exception:
        logger.exception("Unexpected error fetching weather forecast")
        return jsonify({'error': 'Failed to fetch weather forecast'}), 502
