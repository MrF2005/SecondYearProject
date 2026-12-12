# AI-assisted: Claude Sonnet 4.6, 2026-04-20
"""
Rolling SQLite store for historical TRUST movement events.

We keep the most recent 7 days of regional train movements so the
``/api/rail/reliability/<crs>`` endpoint can surface typical on-time
percentages and mean delays by hour-of-day for each station. This is the
"historical data layer" the project brief calls out (PDF p. 13).

Design notes
------------
* SQLite is more than fast enough for the write volumes we see (a few dozen
  movements per minute peak) and needs zero operational overhead — a single
  file under ``.cache/`` is enough.
* Writes happen on the STOMP listener thread. Inserts are coalesced into
  batches (up to ``_BATCH_SIZE`` rows or ``_FLUSH_INTERVAL_SECONDS``
  between flushes) so TRUST bursts don't fsync once per message.
* ``reliability_for_crs`` opens its own read-only connection — WAL means
  readers don't block the writer, so a Flask worker doing the 7-day
  aggregate no longer pauses STOMP ingestion.
* Eviction runs opportunistically on flush (cheap, because we only delete
  once per minute at most) so the file size stays bounded.
"""
from __future__ import annotations

import logging
import os
import sqlite3
import threading
import time
from typing import Optional

log = logging.getLogger(__name__)

# Keep the last 7 days of movements — enough to build an "average delay by
# hour-of-day" view without growing the file unboundedly.
RETENTION_DAYS = 7
_RETENTION_SECONDS = RETENTION_DAYS * 24 * 3600

# Don't run the DELETE statement on every call — it would be wasteful.
# Once a minute is a good balance between responsiveness and overhead.
_EVICT_INTERVAL_SECONDS = 60.0

# Coalesce TRUST inserts so we fsync roughly every half-second or every
# 50 rows, whichever comes first. TRUST bursts of hundreds/min used to
# commit per row; batching keeps the write amplification bounded.
_BATCH_SIZE = 50
_FLUSH_INTERVAL_SECONDS = 0.5


class HistoryStore:
    """
    Thread-safe append-only store for TRUST movement history.

    Each insert captures one movement event (TRUST 0003 ARRIVAL/DEPARTURE)
    resolved to a CRS station code. The ``reliability_for_crs`` query then
    aggregates by hour-of-day for display on the reliability endpoint.
    """

    def __init__(self, db_path: str):
        self._db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        # Writer connection — ``check_same_thread=False`` is safe because
        # every mutation is serialised through ``self._lock``. Readers use
        # their own connection (see ``reliability_for_crs``).
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        # See account_db.py for rationale — WAL fails on SMB/CIFS home
        # drives (Lancaster VDI), so degrade to the default journal.
        try:
            self._conn.execute("PRAGMA journal_mode=WAL")
        except sqlite3.Error as exc:
            log.warning(
                "WAL journaling not available at %s (%s); "
                "using default rollback journal",
                db_path, exc,
            )
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._lock = threading.Lock()
        self._last_evict_ts = 0.0
        # Pending rows accumulate here between flushes.
        self._pending: list[tuple] = []
        self._last_flush_ts = 0.0
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS movements (
                    train_id TEXT NOT NULL,
                    toc_id TEXT,
                    crs TEXT NOT NULL,
                    stanox TEXT,
                    event_type TEXT,
                    variation_mins INTEGER NOT NULL DEFAULT 0,
                    variation_status TEXT,
                    actual_ts INTEGER NOT NULL,
                    recorded_ts INTEGER NOT NULL
                )
            """)
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_mov_crs_ts "
                "ON movements (crs, recorded_ts)"
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_mov_recorded "
                "ON movements (recorded_ts)"
            )
            self._conn.commit()

    def record_movement(self, *, train_id: str, toc_id: str, crs: str,
                        stanox: str, event_type: str, variation_mins: int,
                        variation_status: str,
                        actual_ts: Optional[int]) -> None:
        """
        Append one TRUST movement event. No-op when ``crs`` is empty — we
        can't aggregate by station without it, and CORPUS may not yet be
        loaded during startup.
        """
        if not crs:
            return
        now = int(time.time())
        row = (
            train_id, toc_id, crs, stanox, event_type,
            int(variation_mins or 0), variation_status or "",
            int(actual_ts or now * 1000), now,
        )
        with self._lock:
            self._pending.append(row)
            now_mono = time.monotonic()
            should_flush = (
                len(self._pending) >= _BATCH_SIZE
                or now_mono - self._last_flush_ts >= _FLUSH_INTERVAL_SECONDS
            )
            if should_flush:
                self._flush_locked(now_mono, now)

    def _flush_locked(self, now_mono: float, now: int) -> None:
        """Commit pending rows. Caller must hold ``self._lock``."""
        if not self._pending:
            self._last_flush_ts = now_mono
            return
        self._conn.executemany(
            "INSERT INTO movements "
            "(train_id, toc_id, crs, stanox, event_type, variation_mins, "
            " variation_status, actual_ts, recorded_ts) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            self._pending,
        )
        self._conn.commit()
        self._pending.clear()
        self._last_flush_ts = now_mono
        self._maybe_evict(now)

    def _maybe_evict(self, now: int) -> None:
        if now - self._last_evict_ts < _EVICT_INTERVAL_SECONDS:
            return
        cutoff = now - _RETENTION_SECONDS
        self._conn.execute(
            "DELETE FROM movements WHERE recorded_ts < ?", (cutoff,),
        )
        self._conn.commit()
        self._last_evict_ts = now

    def reliability_for_crs(self, crs: str, days: int = RETENTION_DAYS) -> dict:
        """
        Summary + per-hour-of-day breakdown for a station.

        Returns:
          {
            "crs": "LAN",
            "window_days": 7,
            "samples": 1234,
            "on_time_pct": 87.3,
            "avg_delay_mins": 1.2,
            "by_hour": [
               {"hour": 0, "samples": 3,  "on_time_pct": 100.0, "avg_delay_mins": 0.0},
               ...
               {"hour": 23, "samples": 8,  "on_time_pct": 62.5, "avg_delay_mins": 4.2},
            ],
          }
        """
        crs = (crs or "").upper()
        cutoff = int(time.time()) - int(days * 24 * 3600)

        # Drain pending rows so the aggregate sees the latest TRUST data.
        # The read connection below uses WAL's snapshot isolation and
        # would otherwise miss rows still sitting in ``_pending``.
        with self._lock:
            self._flush_locked(time.monotonic(), int(time.time()))

        # Dedicated read-only connection — WAL lets it run alongside the
        # writer without contending on ``self._lock``, so a slow 7-day
        # scan no longer stalls STOMP ingestion.
        read_conn = sqlite3.connect(
            f"file:{self._db_path}?mode=ro", uri=True,
        )
        try:
            cur = read_conn.execute(
                "SELECT variation_mins, actual_ts FROM movements "
                "WHERE crs = ? AND recorded_ts >= ?",
                (crs, cutoff),
            )
            rows = cur.fetchall()
        finally:
            read_conn.close()

        samples = len(rows)
        if samples == 0:
            return {
                "crs": crs,
                "window_days": days,
                "samples": 0,
                "on_time_pct": None,
                "avg_delay_mins": None,
                "by_hour": [],
            }

        total_delay = 0
        on_time = 0
        by_hour: dict[int, list[int]] = {h: [] for h in range(24)}
        for variation, actual_ts in rows:
            variation = int(variation or 0)
            total_delay += variation
            # Anything within a minute is effectively on time.
            if abs(variation) <= 1:
                on_time += 1
            hour = _hour_of_day(actual_ts)
            by_hour[hour].append(variation)

        by_hour_list = []
        for h in range(24):
            samples_h = by_hour[h]
            if not samples_h:
                continue
            on_time_h = sum(1 for v in samples_h if abs(v) <= 1)
            avg_h = sum(samples_h) / len(samples_h)
            by_hour_list.append({
                "hour": h,
                "samples": len(samples_h),
                "on_time_pct": round(on_time_h * 100.0 / len(samples_h), 1),
                "avg_delay_mins": round(avg_h, 1),
            })

        return {
            "crs": crs,
            "window_days": days,
            "samples": samples,
            "on_time_pct": round(on_time * 100.0 / samples, 1),
            "avg_delay_mins": round(total_delay / samples, 1),
            "by_hour": by_hour_list,
        }

    def close(self) -> None:
        with self._lock:
            # Drain any buffered rows so shutdown doesn't drop data.
            try:
                self._flush_locked(time.monotonic(), int(time.time()))
            except sqlite3.Error:
                pass
            try:
                self._conn.close()
            except sqlite3.Error:
                pass


def _hour_of_day(actual_ts_ms: int) -> int:
    """
    Extract local-time hour-of-day from a Unix-ms timestamp.

    Fallback to UTC if the timestamp is unusable — safer than raising for
    one bad row and losing the whole aggregate.
    """
    try:
        tm = time.localtime(int(actual_ts_ms) / 1000.0)
        return tm.tm_hour
    except (TypeError, ValueError, OSError):
        return 0
