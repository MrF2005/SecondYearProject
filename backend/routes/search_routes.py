import re
from datetime import datetime

from flask import Blueprint, request, jsonify
from extensions import limiter
from services import journey_planner
from utils import load_json
from validation import VALID_LOCATION, VALID_FILTER

search_bp = Blueprint('search', __name__)

MAX_INPUT_LENGTH = 100


def calculate_arrival(departure, duration_mins):
    hours, mins = map(int, departure.split(':'))
    total_mins = hours * 60 + mins + duration_mins
    arr_hours = (total_mins // 60) % 24
    arr_mins = total_mins % 60
    return f"{arr_hours:02d}:{arr_mins:02d}"


@search_bp.route('/api/routes', methods=['GET'])
@limiter.limit("30 per minute")
def get_routes():
    start = request.args.get('start', '').strip()
    destination = request.args.get('destination', '').strip()
    filters = request.args.get('filters', '').strip()
    travel_time = request.args.get('time', '').strip()

    if not start or not destination:
        return jsonify({'error': 'Both start and destination are required'}), 400

    if len(start) > MAX_INPUT_LENGTH or len(destination) > MAX_INPUT_LENGTH:
        return jsonify({'error': 'Input too long'}), 400

    if not VALID_LOCATION.match(start) or not VALID_LOCATION.match(destination):
        return jsonify({'error': 'Invalid characters in input'}), 400

    if filters and not VALID_FILTER.match(filters):
        return jsonify({'error': 'Invalid characters in filters'}), 400

    # Try the graph router first — it resolves start/destination to real
    # NaPTAN stops and plans across the regional TransXChange timetable.
    matched = journey_planner.plan(start, destination)

    # Fallback: the small hardcoded routes.json for legacy city-level pairs.
    if not matched:
        all_routes = load_json('routes.json')
        matched = [
            r for r in all_routes
            if r['start'].lower() == start.lower()
            and r['destination'].lower() == destination.lower()
        ]

    if filters:
        allowed_modes = [f.strip().lower() for f in filters.split(',')]
        filtered = []
        for route in matched:
            if route['mode'] in allowed_modes:
                filtered.append(route)
            elif route['mode'] == 'mixed' and any(m in allowed_modes for m in ('bus', 'train')):
                if 'bus' in allowed_modes and 'train' in allowed_modes:
                    filtered.append(route)
        matched = filtered

    matched.sort(key=lambda r: r['price'])

    cheapest_price = matched[0]['price'] if matched else None
    fastest_duration = min(r['duration_mins'] for r in matched) if matched else None

    # Use provided time or default to current time
    if travel_time and re.match(r'^\d{2}:\d{2}$', travel_time):
        departure_time = travel_time
    else:
        departure_time = datetime.now().strftime('%H:%M')

    results = []
    for i, route in enumerate(matched):
        result = {
            'id': i + 1,
            'type': route['mode'],
            'departure': departure_time,
            'arrival': calculate_arrival(departure_time, route['duration_mins']),
            'duration': route['duration'],
            'duration_mins': route['duration_mins'],
            'transfers': route['transfers'],
            'price': f"£{route['price']:.2f}",
            'status': route['status'],
            'badge': None,
            'steps': route['steps']
        }

        if route['price'] == cheapest_price:
            result['badge'] = 'recommended'
        elif route['duration_mins'] == fastest_duration:
            result['badge'] = 'fastest'

        results.append(result)

    return jsonify(results)
