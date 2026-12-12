"""
HTTP client with connection pooling, retry logic, and streaming support.

Designed for fetching from transport.scc.lancs.ac.uk which serves a mix of
large static files (89MB+), frequently polled feeds, and XML/JSON/gzip data.
"""

from __future__ import annotations
import gzip
import io
import logging
import time
from typing import Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from live_data.config import (
    FEED_BASE_URL,
    HTTP_TIMEOUT,
    HTTP_TIMEOUT_LARGE,
    HTTP_MAX_RETRIES,
    HTTP_RETRY_BACKOFF,
    HTTP_POOL_CONNECTIONS,
    HTTP_POOL_MAXSIZE,
)

log = logging.getLogger(__name__)


def _build_session() -> requests.Session:
    """Create a Session with connection pooling and retry strategy."""
    session = requests.Session()
    # Deliberately omit 429 from the retry list: when the feed server tells
    # us we're over the rate limit, the correct response is to back off, not
    # to hammer the same URL three more times on top. 5xx responses still
    # retry since those are transient server-side faults, not a throttling
    # signal. The poller loop's exponential backoff will handle persistent
    # 429s at a higher level by widening the inter-cycle gap.
    retry = Retry(
        total=HTTP_MAX_RETRIES,
        backoff_factor=HTTP_RETRY_BACKOFF,
        status_forcelist=[500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(
        pool_connections=HTTP_POOL_CONNECTIONS,
        pool_maxsize=HTTP_POOL_MAXSIZE,
        max_retries=retry,
    )
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session.headers.update({
        "Accept-Encoding": "gzip, deflate",
        "User-Agent": "SCC200-TransportApp/1.0",
    })
    return session


# Module-level shared session (thread-safe per requests docs)
_session: Optional[requests.Session] = None


def get_session() -> requests.Session:
    global _session
    if _session is None:
        _session = _build_session()
    return _session


def fetch(path: str, params: Optional[dict] = None,
          timeout: Optional[float] = None) -> requests.Response:
    """
    Fetch a path from the transport feed server.

    Args:
        path: URL path (e.g., "/rail/corpus")
        params: Optional query parameters
        timeout: Request timeout in seconds (default: HTTP_TIMEOUT)

    Returns:
        requests.Response object

    Raises:
        requests.RequestException on network errors (after retries)
    """
    url = f"{FEED_BASE_URL}{path}"
    t = timeout or HTTP_TIMEOUT
    start = time.monotonic()

    try:
        resp = get_session().get(url, params=params, timeout=t)
        elapsed = time.monotonic() - start
        log.debug("GET %s → %d (%.1fs, %s bytes)",
                  path, resp.status_code, elapsed,
                  resp.headers.get("content-length", "?"))
        resp.raise_for_status()
        return resp
    except requests.RequestException:
        elapsed = time.monotonic() - start
        log.warning("GET %s failed after %.1fs", path, elapsed)
        raise


def fetch_json(path: str, params: Optional[dict] = None,
               timeout: Optional[float] = None) -> dict | list:
    """Fetch and parse JSON response."""
    resp = fetch(path, params=params, timeout=timeout)
    return resp.json()


def fetch_text(path: str, params: Optional[dict] = None,
               timeout: Optional[float] = None) -> str:
    """Fetch and return response as text."""
    resp = fetch(path, params=params, timeout=timeout)
    return resp.text


def fetch_xml_bytes(path: str, params: Optional[dict] = None,
                    timeout: Optional[float] = None) -> bytes:
    """Fetch and return raw bytes (for XML streaming parse)."""
    resp = fetch(path, params=params, timeout=timeout)
    return resp.content


def fetch_gzipped_json(path: str,
                       timeout: Optional[float] = None) -> dict | list:
    """
    Fetch a gzipped JSON response and decompress.
    Used for /rail/schedule which is ~122MB gzipped.
    """
    import json
    resp = fetch(path, timeout=timeout or HTTP_TIMEOUT_LARGE)
    content = resp.content

    # Server may return pre-gzipped content or requests may auto-decompress
    try:
        return json.loads(content)
    except (json.JSONDecodeError, UnicodeDecodeError):
        decompressed = gzip.decompress(content)
        return json.loads(decompressed)


def stream_large_file(path: str, chunk_size: int = 65536,
                      timeout: Optional[float] = None) -> io.BytesIO:
    """
    Stream a large file into an in-memory buffer.
    Used for BPLAN (89MB), NaPTAN (17MB+), etc.
    """
    url = f"{FEED_BASE_URL}{path}"
    t = timeout or HTTP_TIMEOUT_LARGE
    buf = io.BytesIO()
    total = 0

    log.info("Streaming %s ...", path)
    start = time.monotonic()

    resp = get_session().get(url, stream=True, timeout=t)
    resp.raise_for_status()

    for chunk in resp.iter_content(chunk_size=chunk_size):
        buf.write(chunk)
        total += len(chunk)

    elapsed = time.monotonic() - start
    log.info("Streamed %s: %.1f MB in %.1fs",
             path, total / 1_048_576, elapsed)

    buf.seek(0)
    return buf
