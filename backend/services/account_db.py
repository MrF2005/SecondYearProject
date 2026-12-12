"""
SQLite-backed persistence for accounts (users + sessions).

Replaces the previous ``users.json`` / ``sessions.json`` full-file rewrites
with per-row upserts so a login or preference update no longer costs the
size of the whole user base in disk I/O.

User and session records are stored as JSON blobs in a single ``record``
column to keep the in-memory API shape unchanged — ``account_service``
continues to work with plain dicts and only swaps the persistence layer.

One-off migration runs on startup if ``accounts.db`` is empty and the
legacy JSON files exist, so existing installs upgrade without manual
steps. The legacy files are left on disk (they're gitignored) and can be
deleted once the SQLite copy is confirmed good.
"""
from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
from typing import Iterable, Optional

from utils import load_json_uncached

log = logging.getLogger(__name__)

_DB_FILENAME = "accounts.db"
_USERS_JSON = "users.json"
_SESSIONS_JSON = "sessions.json"


class AccountDB:
    """
    Thread-safe SQLite store for users and sessions.

    All mutations serialise through ``self._lock``. WAL journaling keeps
    readers from blocking writers if we ever need concurrent reads.
    """

    def __init__(self, db_path: str):
        self._db_path = db_path
        os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
        # ``check_same_thread=False`` is safe here because every DB
        # operation is serialised through ``self._lock``.
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        # WAL needs shared-memory / mmap support from the backing filesystem.
        # Lancaster VDI home drives (SMB/CIFS) don't provide it, so the
        # PRAGMA raises sqlite3.OperationalError there — fall back to the
        # default rollback journal instead of refusing to boot.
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
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT NOT NULL UNIQUE,
                    record TEXT NOT NULL
                )
            """)
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    record TEXT NOT NULL
                )
            """)
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_sessions_user "
                "ON sessions (user_id)"
            )
            self._conn.commit()

    # --- User persistence -------------------------------------------------
    def load_users(self) -> list[dict]:
        with self._lock:
            cur = self._conn.execute("SELECT record FROM users")
            rows = cur.fetchall()
        out = []
        for (blob,) in rows:
            try:
                out.append(json.loads(blob))
            except json.JSONDecodeError:
                log.warning("Skipping corrupt user record in %s", self._db_path)
        return out

    def upsert_user(self, record: dict) -> None:
        user_id = record.get("id")
        email = (record.get("email") or "").strip().lower()
        if not user_id or not email:
            raise ValueError("user record requires id and email")
        blob = json.dumps(record, separators=(",", ":"))
        with self._lock:
            self._conn.execute(
                "INSERT INTO users (id, email, record) VALUES (?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET email=excluded.email, "
                "record=excluded.record",
                (user_id, email, blob),
            )
            self._conn.commit()

    def delete_user(self, user_id: str) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
            self._conn.execute(
                "DELETE FROM sessions WHERE user_id = ?", (user_id,),
            )
            self._conn.commit()

    # --- Session persistence ---------------------------------------------
    def load_sessions(self) -> list[dict]:
        with self._lock:
            cur = self._conn.execute("SELECT record FROM sessions")
            rows = cur.fetchall()
        out = []
        for (blob,) in rows:
            try:
                out.append(json.loads(blob))
            except json.JSONDecodeError:
                log.warning("Skipping corrupt session record in %s", self._db_path)
        return out

    def upsert_session(self, record: dict) -> None:
        token_hash = record.get("token_hash")
        user_id = record.get("user_id")
        if not token_hash or not user_id:
            raise ValueError("session record requires token_hash and user_id")
        blob = json.dumps(record, separators=(",", ":"))
        with self._lock:
            self._conn.execute(
                "INSERT INTO sessions (token_hash, user_id, record) "
                "VALUES (?,?,?) "
                "ON CONFLICT(token_hash) DO UPDATE SET "
                "user_id=excluded.user_id, record=excluded.record",
                (token_hash, user_id, blob),
            )
            self._conn.commit()

    def delete_session(self, token_hash: str) -> None:
        with self._lock:
            self._conn.execute(
                "DELETE FROM sessions WHERE token_hash = ?", (token_hash,),
            )
            self._conn.commit()

    # --- Bulk helpers (used only for one-off migration) ------------------
    def seed_users(self, records: Iterable[dict]) -> int:
        count = 0
        with self._lock:
            for record in records:
                try:
                    user_id = record.get("id")
                    email = (record.get("email") or "").strip().lower()
                    if not user_id or not email:
                        continue
                    blob = json.dumps(record, separators=(",", ":"))
                    self._conn.execute(
                        "INSERT OR IGNORE INTO users (id, email, record) "
                        "VALUES (?,?,?)",
                        (user_id, email, blob),
                    )
                    count += 1
                except (sqlite3.Error, TypeError):
                    continue
            self._conn.commit()
        return count

    def seed_sessions(self, records: Iterable[dict]) -> int:
        count = 0
        with self._lock:
            for record in records:
                try:
                    token_hash = record.get("token_hash")
                    user_id = record.get("user_id")
                    if not token_hash or not user_id:
                        continue
                    blob = json.dumps(record, separators=(",", ":"))
                    self._conn.execute(
                        "INSERT OR IGNORE INTO sessions "
                        "(token_hash, user_id, record) VALUES (?,?,?)",
                        (token_hash, user_id, blob),
                    )
                    count += 1
                except (sqlite3.Error, TypeError):
                    continue
            self._conn.commit()
        return count

    def is_empty(self) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "SELECT (SELECT COUNT(*) FROM users) + "
                "(SELECT COUNT(*) FROM sessions)"
            )
            return cur.fetchone()[0] == 0

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except sqlite3.Error:
                pass


def _maybe_migrate(db: AccountDB) -> None:
    """Seed the DB from legacy JSON files on first boot."""
    if not db.is_empty():
        return

    users_migrated = 0
    sessions_migrated = 0

    try:
        raw = load_json_uncached(_USERS_JSON)
        if isinstance(raw, list):
            users_migrated = db.seed_users(
                r for r in raw if isinstance(r, dict)
            )
    except FileNotFoundError:
        pass
    except (OSError, json.JSONDecodeError) as exc:
        log.warning("Failed reading %s during migration: %s", _USERS_JSON, exc)

    try:
        raw = load_json_uncached(_SESSIONS_JSON)
        if isinstance(raw, list):
            sessions_migrated = db.seed_sessions(
                r for r in raw if isinstance(r, dict)
            )
    except FileNotFoundError:
        pass
    except (OSError, json.JSONDecodeError) as exc:
        log.warning("Failed reading %s during migration: %s",
                    _SESSIONS_JSON, exc)

    if users_migrated or sessions_migrated:
        log.info("Migrated %d users and %d sessions from legacy JSON",
                 users_migrated, sessions_migrated)


_default_db: Optional[AccountDB] = None
_default_db_lock = threading.Lock()


def get_db() -> AccountDB:
    """Return the process-wide AccountDB singleton, opening it on first call."""
    global _default_db
    if _default_db is not None:
        return _default_db
    with _default_db_lock:
        if _default_db is not None:
            return _default_db
        primary_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            _DB_FILENAME,
        )
        # SMB/CIFS home drives (Lancaster VDI H-drive) don't support the
        # byte-range locks SQLite needs, so even a first-time CREATE TABLE
        # raises "database is locked". Fall through to /tmp, which is a
        # local filesystem and behaves correctly.
        try:
            db = AccountDB(primary_path)
        except sqlite3.OperationalError as exc:
            fallback_path = os.path.join(
                "/tmp",
                f"scc200-8-2-{_DB_FILENAME}-{os.environ.get('USER', 'default')}",
            )
            log.warning(
                "SQLite can't lock %s (%s); using %s instead",
                primary_path, exc, fallback_path,
            )
            db = AccountDB(fallback_path)
        _maybe_migrate(db)
        _default_db = db
        return _default_db
