# AI-assisted: Claude Sonnet 4.6, 2026-04-20
"""
Tests for the 429 rate-limit error handler in ``app.py``.

We don't want to actually import ``app.py`` — importing it spawns the
Flask-Limiter default in-memory store, starts the live-feed manager at
module scope, and pulls in Talisman / CORS. A tiny Flask app registered
with the same handler pattern is enough to exercise the contract: when
any route yields a 429 response, the JSON body must match what the
frontend expects.
"""
from __future__ import annotations

import pytest
from flask import Flask, jsonify

from extensions import limiter


@pytest.fixture()
def client():
    app = Flask("test-rate-limit")
    app.config["RATELIMIT_HEADERS_ENABLED"] = True
    # Fresh limiter wiring for the test app; the module-level limiter
    # carries state between tests otherwise.
    limiter.init_app(app)

    # Same handler body registered by backend/app.py, lifted out so the
    # test doesn't need to import the full production app module.
    @app.errorhandler(429)
    def ratelimit_handler(_e):
        return jsonify({"error": "Rate limit exceeded. Please try again later."}), 429

    @app.route("/ping")
    @limiter.limit("2 per minute")
    def _ping():
        return jsonify({"ok": True})

    with app.test_client() as c:
        yield c


def test_first_two_requests_succeed(client):
    for _ in range(2):
        resp = client.get("/ping")
        assert resp.status_code == 200
        assert resp.get_json() == {"ok": True}


def test_third_request_is_blocked_with_json_body(client):
    # Exhaust the 2/min budget, then the next request must 429 with a JSON
    # body the frontend can surface without crashing on text parsing.
    for _ in range(2):
        client.get("/ping")

    resp = client.get("/ping")

    assert resp.status_code == 429
    body = resp.get_json()
    assert body is not None, "429 response must be JSON, not HTML"
    assert "error" in body
    assert "Rate limit" in body["error"]


def test_429_response_content_type_is_json(client):
    for _ in range(2):
        client.get("/ping")
    resp = client.get("/ping")

    # flask's ``jsonify`` sets application/json; the frontend reads the
    # MIME type to decide between toast text and banner.
    assert resp.status_code == 429
    assert resp.content_type.startswith("application/json")
