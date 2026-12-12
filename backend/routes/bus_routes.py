from flask import Blueprint, request, jsonify, current_app, after_this_request
from extensions import limiter
from live_data.config import LOCATION_TO_CRS
from services import bus_service, naptan_service
from validation import VALID_LOCATION, VALID_FILTER, VALID_STOP_QUERY

bus_bp = Blueprint('bus', __name__)

ALLOWED_TYPES = {'bus', 'train'}


@bus_bp.route('/api/live-tracker', methods=['GET'])
@limiter.limit("30 per minute")
def get_live_tracker():
    """Return live bus and train summaries from the feed manager store."""
    @after_this_request
    def _set_cache_headers(response):
        response.headers["Cache-Control"] = "public, max-age=5"
        return response

    store = current_app.config["FEED_MANAGER"].store

    # Bus items are pre-shaped by the poller (see BusLivePoller._update_api_views)
    buses = store.get_bus_headline()

    # Build train items from departure boards (use LAN as default)
    trains = []
    for crs in ["LAN", "PRE"]:
        dep_data = store.get_departures(crs)
        if dep_data:
            for dep in dep_data.get("departures", [])[:3]:
                trains.append({
                    "id": len(trains) + 1,
                    "destination": f"To {dep.get('destination', 'Unknown')}",
                    "time": dep.get("scheduled_time", ""),
                    "platform": f"{crs} Plat. {dep.get('platform', '?')}",
                    "duration": "",
                    "status": dep.get("status", "on-time"),
                })

    return jsonify({"buses": buses[:5], "trains": trains[:5]})


@bus_bp.route('/api/departures', methods=['GET'])
@limiter.limit("30 per minute")
def get_departures():
    location = request.args.get('location', '').strip()

    if not location:
        return jsonify({'error': 'location is required'}), 400

    if len(location) > 100:
        return jsonify({'error': 'Input too long'}), 400

    if not VALID_LOCATION.match(location):
        return jsonify({'error': 'Invalid characters in location'}), 400

    types_param = request.args.get('types', '').strip()
    if types_param and not VALID_FILTER.match(types_param):
        return jsonify({'error': 'Invalid characters in types'}), 400

    allowed_types = {t.strip().lower() for t in types_param.split(',') if t.strip()} if types_param else ALLOWED_TYPES

    # Try live data first
    store = current_app.config["FEED_MANAGER"].store
    results = []

    crs = LOCATION_TO_CRS.get(location.lower())

    if "train" in allowed_types and crs:
        dep_data = store.get_departures(crs)
        if dep_data:
            for dep in dep_data.get("departures", []):
                results.append({
                    "id": len(results) + 1,
                    "type": "train",
                    "service": dep.get("operator", "Train"),
                    "destination": dep.get("destination", ""),
                    "scheduled": dep.get("scheduled_time", ""),
                    "expected": dep.get("expected_time"),
                    "status": dep.get("status", "on-time"),
                    "platform": dep.get("platform"),
                    "duration": "",
                    "delayMins": dep.get("delay_mins", 0),
                })

    if "bus" in allowed_types:
        # Pre-shaped by the poller; assign ids here so they interleave
        # with the train ids above.
        bus_id = len(results)
        for item in store.get_bus_departure_view():
            bus_id += 1
            results.append({"id": bus_id, **item})

    return jsonify(results)


@bus_bp.route('/api/bus/live/<stop_id>', methods=['GET'])
@limiter.limit("30 per minute")
def live_bus_times(stop_id):
    if not VALID_STOP_QUERY.match(stop_id):
        return jsonify({'error': 'Invalid stop ID format'}), 400
    try:
        data = bus_service.get_live_bus_times(stop_id)
    except NotImplementedError:
        return jsonify({'error': 'Not yet implemented'}), 501
    return jsonify(data)


@bus_bp.route('/api/bus/stops/search', methods=['GET'])
@limiter.limit("30 per minute")
def search_stops():
    """
    Search for bus stops by name, locality, or ATCO code.
    
    Query parameters:
        q: Search query (required)
        type: Filter by 'bus' or 'train' (optional)
        locality: Filter by locality (optional)
    """
    query = request.args.get('q', '').strip()
    stop_type = request.args.get('type', '').strip().lower() or None
    locality = request.args.get('locality', '').strip() or None

    try:
        limit = int(request.args.get('limit', 50))
    except ValueError:
        return jsonify({'error': 'limit must be an integer'}), 400
    limit = max(1, min(limit, 200))

    if not query:
        return jsonify({'error': 'Search query (q parameter) is required'}), 400

    if len(query) > 100:
        return jsonify({'error': 'Query too long'}), 400

    # Validate stop_type if provided
    if stop_type and stop_type not in ['bus', 'train']:
        return jsonify({'error': "Type must be 'bus' or 'train'"}), 400

    try:
        stops = naptan_service.find_stops(query, stop_type=stop_type,
                                          locality=locality, limit=limit)
        return jsonify({
            'query': query,
            'count': len(stops),
            'stops': stops
        })
    except Exception:
        current_app.logger.exception('bus stop search failed')
        return jsonify({'error': 'Failed to search bus stops'}), 500


@bus_bp.route('/api/bus/stops/localities', methods=['GET'])
@limiter.limit("30 per minute")
def get_localities():
    """Get list of all available localities."""
    try:
        localities = naptan_service.get_localities()
        return jsonify({
            'count': len(localities),
            'localities': localities
        })
    except Exception:
        current_app.logger.exception('loading bus localities failed')
        return jsonify({'error': 'Failed to load localities'}), 500
