"""
Rail schedule downloader — streams the Network Rail CIF JSONL feed
(``/rail/schedule`` → AWS S3 redirect to ``toc-full.gz``, ~120 MB gzipped).

Exposes one public helper, :func:`stream_rail_schedule`, that yields decoded
JSONL lines so the CIF parser can consume them without loading the whole
feed into memory. The HTTP layer keeps the request alive with
``stream=True`` while :func:`gzip.GzipFile` wraps the raw response for
on-the-fly decompression.
"""
from __future__ import annotations

import gzip
import logging
from io import BufferedReader
from typing import Iterator

from live_data.client import get_session
from live_data.config import FEED_BASE_URL, HTTP_TIMEOUT_LARGE, RAIL_SCHEDULE_PATH

log = logging.getLogger(__name__)


def stream_rail_schedule(timeout: int = HTTP_TIMEOUT_LARGE) -> Iterator[bytes]:
    """
    Yield JSONL lines (as bytes) from the upstream rail schedule.

    The upstream endpoint redirects through AWS S3 to a static ``.gz`` file
    with ``Content-Type: application/gzip`` (no ``Content-Encoding: gzip``),
    so :mod:`requests` does not auto-decompress — we wrap the raw socket
    in :class:`gzip.GzipFile` and iterate lines from a buffered reader.
    """
    url = f"{FEED_BASE_URL}{RAIL_SCHEDULE_PATH}"
    log.info("Streaming rail schedule from %s", url)

    resp = get_session().get(url, stream=True, timeout=timeout,
                             allow_redirects=True)
    resp.raise_for_status()
    # Ensure decode_content on the underlying urllib3 response — otherwise
    # Content-Encoding gzip (if the CDN ever adds it) would double-decompress.
    resp.raw.decode_content = True

    gz = gzip.GzipFile(fileobj=resp.raw)  # type: ignore[arg-type]
    reader = BufferedReader(gz)  # type: ignore[arg-type]
    try:
        for line in reader:
            yield line
    finally:
        try:
            reader.close()
        except Exception:
            pass
        try:
            gz.close()
        except Exception:
            pass
        resp.close()
