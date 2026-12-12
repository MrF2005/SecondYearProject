"""
Gunicorn config for running the Flask app in production.

One worker owns the STOMP connection, HTTP pollers, and in-memory
DataStore — running more than one would open duplicate upstream feeds
and split the view across workers. Concurrency is handled by threads
inside that single worker instead.
"""

bind = "0.0.0.0:5001"
workers = 1
worker_class = "gthread"
threads = 8
# Long enough for the bus-position SSE stream's max duration without
# being so long that a genuinely hung worker is never recycled.
timeout = 3700
graceful_timeout = 30
keepalive = 5
# Recycle the worker after this many requests with a small random
# jitter, so any slow memory creep from long-lived feeds doesn't build
# up forever.
max_requests = 10000
max_requests_jitter = 500
accesslog = "-"
errorlog = "-"


def post_worker_init(worker):
    """Start the live-data feed manager once the worker is up."""
    # Import here rather than at module top — gunicorn loads this config
    # before the app package, so a top-level import would fail.
    from app import start_feeds
    start_feeds()
