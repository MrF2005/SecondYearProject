"""
Account service — handles user account operations for local development storage.
"""

import threading
import time
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from secrets import token_urlsafe
from hashlib import sha256
from werkzeug.security import generate_password_hash, check_password_hash

from services.account_db import get_db
from config import SESSION_TTL_SECONDS, MAX_SAVED_JOURNEYS


class AccountServiceError(Exception):
	"""Structured service-layer error with an HTTP status code."""

	def __init__(self, message: str, status_code: int = 400):
		super().__init__(message)
		self.message = message
		self.status_code = status_code


_users_lock = threading.RLock()
_users_by_id: dict[str, dict] = {}
_users_by_email: dict[str, dict] = {}

_sessions_lock = threading.RLock()
_sessions_by_token_hash: dict[str, dict] = {}
# last_seen_at is updated in memory on every authenticated request but we
# only persist it occasionally — it's telemetry, not state that needs to
# survive a crash, and per-request writes dominated the old file-based
# implementation's I/O budget.
_LAST_SEEN_FLUSH_INTERVAL_S = 60.0
_last_seen_flushed_monotonic: dict[str, float] = {}


def _utc_now_iso() -> str:
	return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


def _hash_token(raw_token: str) -> str:
	return sha256(raw_token.encode()).hexdigest()


def _index_user(record: dict) -> None:
	_users_by_id[record['id']] = record
	email_key = (record.get('email') or '').strip().lower()
	if email_key:
		_users_by_email[email_key] = record


def _load_users_from_db() -> None:
	with _users_lock:
		_users_by_id.clear()
		_users_by_email.clear()
		for record in get_db().load_users():
			if record.get('id'):
				_index_user(record)


def _persist_user(record: dict) -> None:
	"""Upsert one user row — O(1) write regardless of total user count."""
	get_db().upsert_user(record)


def _load_sessions_from_db() -> None:
	with _sessions_lock:
		_sessions_by_token_hash.clear()
		for record in get_db().load_sessions():
			if record.get('token_hash'):
				_sessions_by_token_hash[record['token_hash']] = record


def _persist_session(record: dict) -> None:
	get_db().upsert_session(record)


def _delete_session(token_hash: str) -> None:
	get_db().delete_session(token_hash)


_load_users_from_db()
_load_sessions_from_db()


def _verify_session_token(token: str) -> dict:
	"""Look up and validate a session token; raise AccountServiceError if invalid or expired."""
	token_hash = _hash_token(token)
	with _sessions_lock:
		session = _sessions_by_token_hash.get(token_hash)
		if not session or session.get('revoked', False):
			raise AccountServiceError('Invalid or expired session token', 401)

		if session.get('expires_at', '') < _utc_now_iso():
			raise AccountServiceError('Session token has expired', 401)

		# Debounced last_seen update — keep it in memory on every hit,
		# only flush to SQLite every 60 s per token so an idle user's
		# polling doesn't generate one DB write per request.
		now_mono = time.monotonic()
		session['last_seen_at'] = _utc_now_iso()
		last = _last_seen_flushed_monotonic.get(token_hash, 0.0)
		if now_mono - last >= _LAST_SEEN_FLUSH_INTERVAL_S:
			_last_seen_flushed_monotonic[token_hash] = now_mono
			_persist_session(session)

		return session


def register_user(email: str, password: str) -> dict:
	"""Create a new user account and return a safe public profile payload."""
	normalized_email = (email or '').strip().lower()

	with _users_lock:
		if normalized_email in _users_by_email:
			raise AccountServiceError('Registration failed', 400)

		now = _utc_now_iso()
		user_record = {
			'id': str(uuid4()),
			'email': normalized_email,
			'password_hash': generate_password_hash(password, method='pbkdf2:sha256'),
			'created_at': now,
			'updated_at': now,
			'saved_journeys': [],
			'accessibility_preferences': {},
			'live_location': '',
		}
		_index_user(user_record)
		_persist_user(user_record)

	return {
		'message': 'Account created',
		'user': {
			'id': user_record['id'],
			'email': user_record['email'],
			'created_at': user_record['created_at'],
			'saved_journeys': user_record['saved_journeys'],
			'accessibility_preferences': user_record['accessibility_preferences'],
			'live_location': user_record['live_location'],
		},
	}


def login_user(email: str, password: str) -> dict:
	"""Authenticate credentials and return session metadata for the client."""
	normalized_email = (email or '').strip().lower()

	with _users_lock:
		user_record = _users_by_email.get(normalized_email)

	if not user_record or not check_password_hash(user_record.get('password_hash', ''), password):
		raise AccountServiceError('Invalid email or password', 401)

	now = _utc_now_iso()
	expires_at = (datetime.now(timezone.utc) + timedelta(seconds=SESSION_TTL_SECONDS)).isoformat().replace('+00:00', 'Z')

	raw_token = token_urlsafe(32)
	token_hash = _hash_token(raw_token)

	session_record = {
		'token_hash': token_hash,
		'user_id': user_record['id'],
		'created_at': now,
		'expires_at': expires_at,
		'last_seen_at': now,
		'revoked': False,
	}

	with _sessions_lock:
		_sessions_by_token_hash[token_hash] = session_record
		_last_seen_flushed_monotonic[token_hash] = time.monotonic()
		_persist_session(session_record)

	return {
		'message': 'Login successful',
		'token': raw_token,
		'expires_at': expires_at,
		'user': {
			'id': user_record['id'],
			'email': user_record['email'],
		},
	}


def logout_user(token: str) -> dict:
	"""Invalidate an existing session token so it can no longer be used."""
	if not token:
		raise AccountServiceError('Session token is required', 400)

	token_hash = _hash_token(token)
	with _sessions_lock:
		session = _sessions_by_token_hash.get(token_hash)
		if not session:
			raise AccountServiceError('Session token not found', 401)
		session['revoked'] = True
		_persist_session(session)

	return {'message': 'Logged out successfully'}


def get_profile(token: str) -> dict:
	"""Return the authenticated user's profile, preferences, and saved journeys."""
	if not token:
		raise AccountServiceError('Session token is required', 400)

	session = _verify_session_token(token)
	with _users_lock:
		user_record = _users_by_id.get(session.get('user_id', ''))

	if not user_record:
		raise AccountServiceError('User not found', 404)

	return {
		'user': {
			'id': user_record['id'],
			'email': user_record['email'],
			'created_at': user_record['created_at'],
			'updated_at': user_record['updated_at'],
		},
		'saved_journeys': user_record.get('saved_journeys', []),
		'accessibility_preferences': user_record.get('accessibility_preferences', {}),
		'live_location': user_record.get('live_location', ''),
	}


def update_accessibility_preferences(token: str, preferences: dict) -> dict:
	"""Persist partial or full accessibility preference updates for a user."""
	if not token:
		raise AccountServiceError('Session token is required', 400)

	if not isinstance(preferences, dict):
		raise AccountServiceError('Preferences must be a JSON object', 400)

	ALLOWED_PREFERENCE_KEYS = {'dark_theme', 'larger_text', 'dyslexic_font', 'wide_line_spacing'}
	LEGACY_KEY_MAP = {
		'high_contrast': 'dark_theme',
		'reduced_motion': 'wide_line_spacing',
		'screen_reader_hints': 'dyslexic_font',
	}

	normalized_preferences = {}
	for key, value in preferences.items():
		if key in ALLOWED_PREFERENCE_KEYS:
			normalized_preferences[key] = bool(value)
		elif key in LEGACY_KEY_MAP:
			normalized_preferences[LEGACY_KEY_MAP[key]] = bool(value)

	if not normalized_preferences:
		raise AccountServiceError('No supported preference keys provided', 400)

	session = _verify_session_token(token)
	with _users_lock:
		user_record = _users_by_id.get(session.get('user_id', ''))
		if not user_record:
			raise AccountServiceError('User not found', 404)
		prefs = user_record.setdefault('accessibility_preferences', {})
		if not isinstance(prefs, dict):
			prefs = {}
		user_record['accessibility_preferences'] = prefs
		prefs.update(normalized_preferences)
		for legacy_key in ('high_contrast', 'reduced_motion', 'screen_reader_hints'):
			prefs.pop(legacy_key, None)
		user_record['updated_at'] = _utc_now_iso()
		_persist_user(user_record)
		updated_prefs = user_record['accessibility_preferences']

	return {
		'message': 'Preferences updated',
		'accessibility_preferences': updated_prefs,
	}


ALLOWED_LIVE_LOCATIONS = {'', 'Lancaster', 'Preston', 'Blackpool', 'Morecambe', 'Lancaster & Preston'}


def update_live_location(token: str, live_location: str) -> dict:
	"""Persist the user's preferred default location for live updates."""
	if not token:
		raise AccountServiceError('Session token is required', 400)

	if not isinstance(live_location, str):
		raise AccountServiceError('live_location must be a string', 400)

	if live_location not in ALLOWED_LIVE_LOCATIONS:
		raise AccountServiceError('Unsupported live_location value', 400)

	session = _verify_session_token(token)
	with _users_lock:
		user_record = _users_by_id.get(session.get('user_id', ''))
		if not user_record:
			raise AccountServiceError('User not found', 404)
		user_record['live_location'] = live_location
		user_record['updated_at'] = _utc_now_iso()
		_persist_user(user_record)

	return {
		'message': 'Live location updated',
		'live_location': live_location,
	}


def list_saved_journeys(token: str) -> list:
	"""Return all saved journeys for the authenticated user."""
	if not token:
		raise AccountServiceError('Session token is required', 400)

	session = _verify_session_token(token)
	with _users_lock:
		user_record = _users_by_id.get(session.get('user_id', ''))
		if not user_record:
			raise AccountServiceError('User not found', 404)
		return list(user_record.get('saved_journeys', []))


_JOURNEY_FIELD_MAX_LEN = 200


def _validate_journey_field(journey: dict, field: str) -> str:
	value = journey.get(field, '')
	if not isinstance(value, str):
		raise AccountServiceError(f'{field} must be a string', 400)
	if len(value) > _JOURNEY_FIELD_MAX_LEN:
		raise AccountServiceError(
			f'{field} must be {_JOURNEY_FIELD_MAX_LEN} characters or fewer',
			400,
		)
	return value


def add_saved_journey(token: str, journey: dict) -> dict:
	"""Create and store a saved journey for the authenticated user."""
	if not token:
		raise AccountServiceError('Session token is required', 400)

	if not isinstance(journey, dict):
		raise AccountServiceError('Journey must be a JSON object', 400)

	origin = _validate_journey_field(journey, 'origin')
	destination = _validate_journey_field(journey, 'destination')
	mode = _validate_journey_field(journey, 'mode')
	label = _validate_journey_field(journey, 'label')

	session = _verify_session_token(token)
	now = _utc_now_iso()
	journey_record = {
		'id': str(uuid4()),
		'origin': origin,
		'destination': destination,
		'mode': mode,
		'label': label,
		'created_at': now,
	}

	with _users_lock:
		user_record = _users_by_id.get(session.get('user_id', ''))
		if not user_record:
			raise AccountServiceError('User not found', 404)

		saved = user_record.setdefault('saved_journeys', [])
		if len(saved) >= MAX_SAVED_JOURNEYS:
			raise AccountServiceError(f'Cannot save more than {MAX_SAVED_JOURNEYS} journeys', 400)

		saved.append(journey_record)
		user_record['updated_at'] = now
		_persist_user(user_record)

	return {
		'message': 'Journey saved',
		'journey': journey_record,
	}


def delete_saved_journey(token: str, journey_id: str) -> dict:
	"""Remove a saved journey by identifier for the authenticated user."""
	if not token:
		raise AccountServiceError('Session token is required', 400)

	if not journey_id:
		raise AccountServiceError('Journey ID is required', 400)

	session = _verify_session_token(token)
	with _users_lock:
		user_record = _users_by_id.get(session.get('user_id', ''))
		if not user_record:
			raise AccountServiceError('User not found', 404)

		saved = user_record.get('saved_journeys', [])
		filtered = [j for j in saved if j.get('id') != journey_id]
		if len(filtered) == len(saved):
			raise AccountServiceError('Journey not found', 404)

		user_record['saved_journeys'] = filtered
		user_record['updated_at'] = _utc_now_iso()
		_persist_user(user_record)

	return {'message': 'Journey deleted'}
