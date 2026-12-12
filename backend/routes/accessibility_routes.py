from flask import Blueprint, request, jsonify
from extensions import limiter
from services import bus_service, rail_service
from utils import load_json
from validation import VALID_LOCATION, VALID_FILTER

accessibility_bp = Blueprint('accessibility', __name__)

ACCESSIBILITY_FILTERS = {
    'wheelchair_access',
    'visual_impairment',
    'hearing_impairment',
    'mobility_issues',
    'service_animal',
    'step_free_access',
    'raised_platform',
    'avoid_long_walks'
}


@accessibility_bp.route('/api/accessible-transit', methods=['GET'])
@limiter.limit("30 per minute")
def get_accessible_transit():
    """
    Get transit options filtered by accessibility requirements.
    Query params:
    - location: departure location (required)
    - accessibility: comma-separated list of accessibility needs
    - mode: 'bus', 'train', or 'all' (default: 'all')
    """
    location = request.args.get('location', '').strip()
    
    if not location:
        return jsonify({'error': 'location is required'}), 400
    
    if len(location) > 100:
        return jsonify({'error': 'Input too long'}), 400
    
    if not VALID_LOCATION.match(location):
        return jsonify({'error': 'Invalid characters in location'}), 400
    
    # Parse accessibility requirements
    a11y_param = request.args.get('accessibility', '').strip()
    accessibility_needs = set()
    
    if a11y_param:
        needs = {n.strip().lower() for n in a11y_param.split(',') if n.strip()}
        accessibility_needs = needs & ACCESSIBILITY_FILTERS
    
    # Get transit mode filter
    mode = request.args.get('mode', 'all').strip().lower()
    if mode not in ['bus', 'train', 'all']:
        mode = 'all'
    
    # TODO: wire to store.get_departures(crs) once we have a NaPTAN→CRS
    # resolver that matches the free-form `location` query this endpoint takes.
    # For now, degrade gracefully if the seed file is absent.
    try:
        all_departures = load_json('departures.json')
    except (FileNotFoundError, OSError):
        all_departures = {}

    results = []
    location_departures = all_departures.get(location.lower(), []) if isinstance(all_departures, dict) else []
    
    for departure in location_departures:
        # Apply mode filter
        if mode != 'all' and departure['type'] != mode:
            continue
        
        # Apply accessibility filters
        departure_accessible = is_accessible(departure, accessibility_needs)
        
        if departure_accessible:
            # Add accessibility tags to departure
            departure['accessibility_features'] = get_accessible_features(departure)
            results.append(departure)
    
    return jsonify({
        'location': location,
        'accessibility_filters_applied': list(accessibility_needs),
        'results': results,
        'count': len(results)
    })


def is_accessible(departure, accessibility_needs):
    """
    Check if a departure meets the specified accessibility needs.
    """
    if not accessibility_needs:
        return True
    
    # Get available accessibility features for this transit
    features = get_accessible_features(departure)
    
    # Check if all required accessibility needs are met
    for need in accessibility_needs:
        if need not in features:
            return False
    
    return True


def get_accessible_features(departure):
    """
    Determine what accessibility features are available for a departure.
    In a real system, this would pull from actual transit data.
    For now, we'll use a simple heuristic based on departure type and operator.
    """
    features = set()
    transit_type = departure.get('type', 'bus').lower()
    operator = departure.get('operator', 'Unknown').lower()
    
    # Buses typically have common accessibility features
    if transit_type == 'bus':
        features.add('wheelchair_access')
        features.add('service_animal')
        
        # Most modern buses have audio announcements
        if 'modern' in operator or 'express' in operator:
            features.add('hearing_impairment')
            features.add('visual_impairment')
        
        # Accessible stops usually have step-free access
        if 'stop_id' in departure and departure['stop_id']:
            features.add('step_free_access')
            features.add('raised_platform')
    
    # Trains typically have more comprehensive accessibility
    elif transit_type == 'train':
        features.add('wheelchair_access')
        features.add('visual_impairment')
        features.add('hearing_impairment')
        features.add('mobility_issues')
        features.add('service_animal')
        features.add('step_free_access')
        features.add('raised_platform')
    
    # Most transit doesn't require long walks between stops
    if transit_type in ['bus', 'train']:
        features.add('avoid_long_walks')
    
    return list(features)


@accessibility_bp.route('/api/accessibility-info', methods=['GET'])
@limiter.limit("30 per minute")
def get_accessibility_info():
    """Get general accessibility information about transit operators and stops."""
    return jsonify({
        'accessibility_features': list(ACCESSIBILITY_FILTERS),
        'operators_with_features': {
            'bus': {
                'wheelchair_access': True,
                'visual_impairment': True,
                'hearing_impairment': True,
                'service_animal': True,
                'step_free_access': True,
                'raised_platform': True,
                'avoid_long_walks': True
            },
            'train': {
                'wheelchair_access': True,
                'visual_impairment': True,
                'hearing_impairment': True,
                'mobility_issues': True,
                'service_animal': True,
                'step_free_access': True,
                'raised_platform': True,
                'avoid_long_walks': True
            }
        },
        'feature_descriptions': {
            'wheelchair_access': 'Wheelchair accessible vehicles and stops',
            'visual_impairment': 'Audio announcements and braille information',
            'hearing_impairment': 'Visual displays and captioning available',
            'mobility_issues': 'Accessible seating and handholds',
            'service_animal': 'Service animals permitted on board',
            'step_free_access': 'No steps required to board',
            'raised_platform': 'Raised platform stops available',
            'avoid_long_walks': 'Close connection times between transfers'
        }
    })
