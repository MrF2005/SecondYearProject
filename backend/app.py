import atexit
import logging
import os

from flask import Flask, send_from_directory, jsonify
from flask_cors import CORS
from flask_talisman import Talisman

from config import CORS_ORIGINS
from extensions import limiter, compress
from routes.search_routes import search_bp
from routes.bus_routes import bus_bp
from routes.rail_routes import rail_bp
from routes.weather_routes import weather_bp
from routes.account_routes import account_bp
from routes.accessibility_routes import accessibility_bp
from routes.feed_routes import feed_bp
from live_data import TransportFeedManager

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), '..', 'frontend', 'dist')

# Set PRODUCTION=true in the deployment environment to flip security-sensitive
# flags that require HTTPS (secure cookies, HSTS via Talisman force_https, etc).
# Treated as a single source of truth throughout this module.
IS_PRODUCTION = os.environ.get('PRODUCTION', 'false').lower() == 'true'

app = Flask(__name__, static_folder=FRONTEND_DIR)
_secret = os.environ.get('SECRET_KEY')
if not _secret:
    raise RuntimeError('SECRET_KEY must be set in .env')
app.secret_key = _secret
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
# Only send the session cookie over HTTPS in production. In development the
# app runs on plain HTTP on localhost, so Secure cookies would never be sent.
app.config['SESSION_COOKIE_SECURE'] = IS_PRODUCTION
app.config['IS_PRODUCTION'] = IS_PRODUCTION
CORS(app, origins=CORS_ORIGINS, supports_credentials=True)
limiter.init_app(app)
compress.init_app(app)

# ---------------------------------------------------------------------------
# Live data feed manager (singleton, shared via app config)
# ---------------------------------------------------------------------------
log = logging.getLogger(__name__)
feed_manager = TransportFeedManager()
app.config["FEED_MANAGER"] = feed_manager


def start_feeds():
    """Start live data feeds in the background.

    Exposed at module scope so gunicorn's ``post_worker_init`` hook can
    boot the feeds once per worker (see ``gunicorn.conf.py``). The dev
    path calls it from the ``__main__`` block below.
    """
    try:
        feed_manager.start(
            load_reference=True,
            enable_stomp=True,
            enable_bus=True,
            enable_rail=True,
            enable_weather=True,
            enable_road=True,
        )
    except Exception as e:
        log.error("Failed to start live data feeds: %s", e)


def _stop_feeds():
    """Gracefully stop all live data feeds."""
    try:
        feed_manager.stop()
    except Exception:
        pass


atexit.register(_stop_feeds)

csp = {
    'default-src': "'self'",
    'script-src': "'self'",
    # NOTE: 'unsafe-inline' is required for inline styles set by Leaflet and a
    # handful of React components. Tracked for removal - move those styles
    # into a stylesheet or nonce them, then tighten this directive.
    'style-src': "'self' https://unpkg.com 'unsafe-inline'",
    'img-src': "'self' https://*.tile.openstreetmap.org https://unpkg.com https://openweathermap.org data:",
    'connect-src': " ".join(["'self'", "https://*.tile.openstreetmap.org"] + CORS_ORIGINS),
    'font-src': "'self'",
}

Talisman(
    app,
    content_security_policy=csp,
    # HTTPS is enforced (HSTS + redirects) only when the app is actually
    # deployed behind TLS. Driven by the PRODUCTION env flag.
    force_https=IS_PRODUCTION,
    frame_options='DENY',
    referrer_policy='strict-origin-when-cross-origin',
    x_content_type_options=True,
    # Intentionally disabled. The X-XSS-Protection header has been deprecated
    # and OWASP (and Chrome/Edge) now recommend disabling it, relying on CSP
    # instead. Do not re-enable without first re-reviewing CSP coverage.
    x_xss_protection=False,
)


@app.errorhandler(429)
def ratelimit_handler(_e):
    return jsonify({'error': 'Rate limit exceeded. Please try again later.'}), 429


# Register blueprints
app.register_blueprint(search_bp)
app.register_blueprint(bus_bp)
app.register_blueprint(rail_bp)
app.register_blueprint(weather_bp)
app.register_blueprint(account_bp)
app.register_blueprint(accessibility_bp)
app.register_blueprint(feed_bp)


@app.route('/')
def serve_home():
    return send_from_directory(FRONTEND_DIR, 'index.html')


@app.route('/.well-known/security.txt')
def security_txt():
    """Serve RFC 9116 security.txt pointing researchers at SECURITY.md.

    Registered before the frontend catch-all so Werkzeug matches this literal
    route first. Keeping the body inline (rather than serving a static file)
    avoids an extra file on disk and lets us parameterise the Expires date
    later if we want to.
    """
    lines = [
        "Contact: https://github.com/noahsmeacock-bit/scc200project/security/advisories/new",
        "Expires: 2027-04-20T00:00:00Z",
        "Preferred-Languages: en",
        "Policy: https://github.com/noahsmeacock-bit/scc200project/blob/main/SECURITY.md",
        "",
    ]
    return "\n".join(lines), 200, {"Content-Type": "text/plain; charset=utf-8"}


@app.route('/<path:filename>')
def serve_frontend(filename):
    return send_from_directory(FRONTEND_DIR, filename)


if __name__ == '__main__':
    start_feeds()
    app.run(debug=os.environ.get('FLASK_DEBUG', 'false').lower() == 'true', host='0.0.0.0', port=5001)
