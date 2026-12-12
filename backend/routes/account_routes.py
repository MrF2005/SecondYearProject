import os

from flask import Blueprint, jsonify, request, make_response
from extensions import limiter
from services import account_service
from services.account_service import AccountServiceError
from validation import VALID_EMAIL, VALID_PASSWORD, VALID_UUID
from config import PASSWORD_MIN_LENGTH, SESSION_TTL_SECONDS

account_bp = Blueprint('account', __name__)

# Mirrors the flag in app.py. Duplicated here so the blueprint does not have
# to reach into app config at request time. Single source of truth is the
# PRODUCTION env var.
_IS_PRODUCTION = os.environ.get('PRODUCTION', 'false').lower() == 'true'


def _get_session_token() -> str:
	"""Read the session token from the HTTP-only cookie."""
	return request.cookies.get('session_token', '')


@account_bp.route('/api/account/register', methods=['POST'])
@limiter.limit("5 per minute; 20 per hour")
def register_account():
	payload = request.get_json(silent=True) or {}
	if not isinstance(payload, dict):
		return jsonify({'error': 'Invalid request body'}), 400

	allowed_keys = {'email', 'password'}
	unknown_keys = set(payload.keys()) - allowed_keys
	if unknown_keys:
		return jsonify({'error': 'Unknown fields in request body'}), 400

	email = str(payload.get('email', '')).strip().lower()
	password = str(payload.get('password', ''))

	if not email or not password:
		return jsonify({'error': 'email and password are required'}), 400

	if len(email) > 254 or not VALID_EMAIL.match(email):
		return jsonify({'error': 'Invalid email format'}), 400

	if len(password) < PASSWORD_MIN_LENGTH or len(password) > 128 or not VALID_PASSWORD.match(password):
		return jsonify({'error': f'Password must be between {PASSWORD_MIN_LENGTH} and 128 characters'}), 400

	try:
		data = account_service.register_user(
			email=email,
			password=password,
		)
	except AccountServiceError as e:
		return jsonify({'error': e.message}), e.status_code
	except NotImplementedError:
		return jsonify({'error': 'Not yet implemented'}), 501
	return jsonify(data), 201


@account_bp.route('/api/account/login', methods=['POST'])
@limiter.limit("10 per minute; 30 per hour")
def login_account():
	payload = request.get_json(silent=True) or {}
	if not isinstance(payload, dict):
		return jsonify({'error': 'Invalid request body'}), 400

	allowed_keys = {'email', 'password'}
	unknown_keys = set(payload.keys()) - allowed_keys
	if unknown_keys:
		return jsonify({'error': 'Unknown fields in request body'}), 400

	email = str(payload.get('email', '')).strip().lower()
	password = str(payload.get('password', ''))

	if not email or not password:
		return jsonify({'error': 'email and password are required'}), 400

	try:
		data = account_service.login_user(
			email=email,
			password=password,
		)
	except AccountServiceError as e:
		return jsonify({'error': e.message}), e.status_code
	except NotImplementedError:
		return jsonify({'error': 'Not yet implemented'}), 501

	resp = make_response(jsonify({'message': data['message'], 'user': data['user']}), 200)
	resp.set_cookie(
		'session_token',
		data['token'],
		httponly=True,
		samesite='Lax',
		# Only mark the cookie Secure when running behind HTTPS. Otherwise the
		# browser would refuse to store or send it during local development.
		secure=_IS_PRODUCTION,
		max_age=SESSION_TTL_SECONDS,
	)
	return resp


@account_bp.route('/api/account/logout', methods=['POST'])
@limiter.limit("30 per minute")
def logout_account():
	token = _get_session_token()

	if not token:
		return jsonify({'error': 'No active session'}), 400

	try:
		data = account_service.logout_user(token=token)
	except AccountServiceError as e:
		return jsonify({'error': e.message}), e.status_code
	except NotImplementedError:
		return jsonify({'error': 'Not yet implemented'}), 501

	resp = make_response(jsonify(data), 200)
	resp.delete_cookie('session_token', samesite='Lax')
	return resp


@account_bp.route('/api/account/me', methods=['GET'])
@limiter.limit("30 per minute")
def get_profile():
	token = _get_session_token()

	if not token:
		return jsonify({'error': 'No active session'}), 401

	try:
		data = account_service.get_profile(token=token)
	except AccountServiceError as e:
		return jsonify({'error': e.message}), e.status_code
	except NotImplementedError:
		return jsonify({'error': 'Not yet implemented'}), 501
	return jsonify(data), 200


@account_bp.route('/api/account/preferences', methods=['PUT'])
@limiter.limit("20 per minute")
def update_preferences():
	token = _get_session_token()

	if not token:
		return jsonify({'error': 'No active session'}), 401

	payload = request.get_json(silent=True) or {}
	if not isinstance(payload, dict):
		return jsonify({'error': 'Invalid request body'}), 400

	try:
		data = account_service.update_accessibility_preferences(
			token=token,
			preferences=payload,
		)
	except AccountServiceError as e:
		return jsonify({'error': e.message}), e.status_code
	except NotImplementedError:
		return jsonify({'error': 'Not yet implemented'}), 501
	return jsonify(data), 200


@account_bp.route('/api/account/live-location', methods=['PUT'])
@limiter.limit("20 per minute")
def update_live_location():
	token = _get_session_token()

	if not token:
		return jsonify({'error': 'No active session'}), 401

	payload = request.get_json(silent=True) or {}
	if not isinstance(payload, dict):
		return jsonify({'error': 'Invalid request body'}), 400

	live_location = payload.get('live_location', '')
	if not isinstance(live_location, str):
		return jsonify({'error': 'live_location must be a string'}), 400

	try:
		data = account_service.update_live_location(token=token, live_location=live_location)
	except AccountServiceError as e:
		return jsonify({'error': e.message}), e.status_code
	except NotImplementedError:
		return jsonify({'error': 'Not yet implemented'}), 501
	return jsonify(data), 200


@account_bp.route('/api/account/journeys', methods=['GET'])
@limiter.limit("20 per minute")
def list_saved_journeys():
	token = _get_session_token()

	if not token:
		return jsonify({'error': 'No active session'}), 401

	try:
		data = account_service.list_saved_journeys(token=token)
	except AccountServiceError as e:
		return jsonify({'error': e.message}), e.status_code
	except NotImplementedError:
		return jsonify({'error': 'Not yet implemented'}), 501
	return jsonify({'journeys': data}), 200


@account_bp.route('/api/account/journeys', methods=['POST'])
@limiter.limit("20 per minute")
def add_saved_journey():
	token = _get_session_token()

	if not token:
		return jsonify({'error': 'No active session'}), 401

	payload = request.get_json(silent=True) or {}
	if not isinstance(payload, dict):
		return jsonify({'error': 'Invalid request body'}), 400

	required_fields = {'origin', 'destination', 'mode'}
	missing_fields = required_fields - set(payload.keys())
	if missing_fields:
		return jsonify({'error': f'Missing required fields: {", ".join(missing_fields)}'}), 400

	try:
		data = account_service.add_saved_journey(token=token, journey=payload)
	except AccountServiceError as e:
		return jsonify({'error': e.message}), e.status_code
	except NotImplementedError:
		return jsonify({'error': 'Not yet implemented'}), 501
	return jsonify(data), 201


@account_bp.route('/api/account/journeys/<journey_id>', methods=['DELETE'])
@limiter.limit("20 per minute")
def delete_saved_journey(journey_id):
	token = _get_session_token()

	if not token:
		return jsonify({'error': 'No active session'}), 401

	if not journey_id or not VALID_UUID.match(journey_id):
		return jsonify({'error': 'Invalid journey ID'}), 400

	try:
		data = account_service.delete_saved_journey(token=token, journey_id=journey_id)
	except AccountServiceError as e:
		return jsonify({'error': e.message}), e.status_code
	except NotImplementedError:
		return jsonify({'error': 'Not yet implemented'}), 501
	return jsonify(data), 200
