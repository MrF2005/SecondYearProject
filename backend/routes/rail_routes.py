import re
from flask import Blueprint, jsonify, current_app
from extensions import limiter
from services import rail_service
from validation import VALID_CRS

rail_bp = Blueprint('rail', __name__)

# TD area identifiers are short alphanumeric codes (e.g. "PX", "M9").
# Keep the pattern strict so the value is safe to log and to look up as a
# dict key without risk of path traversal / injection surprises.
_VALID_TD_AREA = re.compile(r'^[A-Z0-9]{1,4}$')


@rail_bp.route('/api/rail/departures/<station_crs>', methods=['GET'])
@limiter.limit("30 per minute")
def rail_departures(station_crs):
    station_crs = station_crs.upper()
    if not VALID_CRS.match(station_crs):
        return jsonify({'error': 'Invalid station CRS code'}), 400
    try:
        data = rail_service.get_departures(station_crs)
    except NotImplementedError:
        return jsonify({'error': 'Not yet implemented'}), 501
    return jsonify(data)


@rail_bp.route('/api/rail/stomp/status', methods=['GET'])
@limiter.limit("30 per minute")
def stomp_status():
    """Get STOMP connection status for live rail updates."""
    try:
        data = rail_service.connect_stomp_feed()
    except NotImplementedError:
        return jsonify({'error': 'STOMP feed not available'}), 501
    return jsonify(data)


@rail_bp.route('/api/rail/live/<service_id>', methods=['GET'])
@limiter.limit("30 per minute")
def live_train_status(service_id):
    """Get live location and status of a specific train service."""
    try:
        data = rail_service.get_live_train_status(service_id)
    except NotImplementedError:
        return jsonify({'error': 'Live tracking not available'}), 501
    return jsonify(data)


@rail_bp.route('/api/rail/signals/<area>', methods=['GET'])
@limiter.limit("30 per minute")
def signal_state(area):
    """
    Return the current TD S-class signalling state for a TD area.

    The TD feed delivers raw byte updates (SF/SG/SH) that decode into the
    state of signals, points and track circuits within a signalling area.
    We return the latest byte per address, keyed by address.
    """
    area = area.upper()
    if not _VALID_TD_AREA.match(area):
        return jsonify({'error': 'Invalid TD area code'}), 400

    store = current_app.config["FEED_MANAGER"].store
    signals = store.get_signals(area)
    return jsonify({
        "area": area,
        "count": len(signals),
        "signals": signals,
    })


@rail_bp.route('/api/rail/reliability/<station_crs>', methods=['GET'])
@limiter.limit("30 per minute")
def reliability(station_crs):
    """
    On-time percentage and average delay for a station over the rolling
    history window (default 7 days). Broken down by hour of day so the UI
    can surface "Lancaster arrivals are typically 3 min late at 17:00".
    """
    station_crs = station_crs.upper()
    if not VALID_CRS.match(station_crs):
        return jsonify({'error': 'Invalid station CRS code'}), 400

    try:
        data = rail_service.get_reliability(station_crs)
    except NotImplementedError:
        return jsonify({'error': 'History not available'}), 501
    return jsonify(data)
