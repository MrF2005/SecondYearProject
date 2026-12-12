"""
Disk-based cache for large, infrequently-changing reference data.

Persists data across process restarts so that CORPUS (~7 MB), SMART (~7 MB),
NaPTAN (~17 MB), and the rail schedule (~122 MB gzipped) don't need to be
re-fetched on every startup.

Cache directory: backend/live_data/.cache/
Each entry is a gzip-compressed JSON file: {key}.json.gz
  {"saved_at": float (epoch), "data": <any JSON-serialisable object>}

Usage:
    from live_data.disk_cache import disk_cache_load, disk_cache_save

    data = disk_cache_load("corpus", max_age=86400)
    if data is None:
        data = fetch_and_parse_corpus()
        disk_cache_save("corpus", data)
"""

from __future__ import annotations

import gzip
import json
import logging
import os
import time
from typing import Any, Optional

log = logging.getLogger(__name__)

# Cache directory sits alongside this file so it's always findable.
_CACHE_DIR = os.path.join(os.path.dirname(__file__), ".cache")


def _ensure_dir() -> None:
    os.makedirs(_CACHE_DIR, exist_ok=True)


def _path(key: str) -> str:
    # Sanitise the key so it's safe as a filename.
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in key)
    return os.path.join(_CACHE_DIR, f"{safe}.json.gz")


def disk_cache_load(key: str, max_age: float) -> Optional[Any]:
    """
    Load a cached value from disk if it exists and is younger than max_age.

    Args:
        key:     Logical name for the cached dataset (e.g. "corpus").
        max_age: Maximum acceptable age in seconds.

    Returns:
        The cached data, or None if missing / stale / corrupt.
    """
    path = _path(key)
    if not os.path.exists(path):
        return None

    try:
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            entry = json.load(fh)

        age = time.time() - entry["saved_at"]
        if age > max_age:
            log.debug("Disk cache STALE for %r (age %.0fs > %.0fs)", key, age, max_age)
            return None

        log.info("Disk cache HIT for %r (age %.0fs)", key, age)
        return entry["data"]

    except Exception as exc:
        log.warning("Disk cache unreadable for %r: %s — will re-fetch", key, exc)
        return None


def disk_cache_save(key: str, data: Any) -> None:
    """
    Persist data to the disk cache.

    Args:
        key:  Logical name for the dataset.
        data: Any JSON-serialisable Python object.
    """
    _ensure_dir()
    path = _path(key)
    tmp = path + ".tmp"

    try:
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            json.dump({"saved_at": time.time(), "data": data}, fh)
        os.replace(tmp, path)   # atomic on POSIX
        log.info("Disk cache SAVED for %r", key)
    except Exception as exc:
        log.warning("Disk cache write failed for %r: %s", key, exc)
        try:
            os.remove(tmp)
        except OSError:
            pass


def disk_cache_invalidate(key: str) -> bool:
    """
    Remove a cache entry, forcing a fresh fetch next time.

    Returns True if the file existed and was removed.
    """
    path = _path(key)
    try:
        os.remove(path)
        log.info("Disk cache INVALIDATED for %r", key)
        return True
    except FileNotFoundError:
        return False


def disk_cache_age(key: str) -> Optional[float]:
    """Return the age in seconds of a cache entry, or None if not cached."""
    path = _path(key)
    if not os.path.exists(path):
        return None
    try:
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            entry = json.load(fh)
        return time.time() - entry["saved_at"]
    except Exception:
        return None
