"""
SQLite connection handling.

Multiple CLI processes (each a separate OS process) can be invoked at the
same time -- e.g. two users running `--review` simultaneously, or a
`--bulk-review` worker thread writing while another process reads. Plain
SQLite serializes writers and can raise "database is locked" under
contention, so every connection here:

  * enables WAL (Write-Ahead Logging) journal mode, which lets readers
    keep working while a writer is mid-transaction, and
  * sets a busy_timeout so a writer that finds the database locked waits
    and retries instead of failing immediately.
"""
import sqlite3
import threading
from contextlib import contextmanager

import config

_init_lock = threading.Lock()
_initialized = False


def _configure(connection: sqlite3.Connection) -> None:
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA busy_timeout = 5000")


def get_connection() -> sqlite3.Connection:
    """Return a new connection. Safe to call from any thread/process --
    each caller gets its own connection object (sqlite3 connections are
    not safe to share across threads)."""
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(config.DB_PATH), timeout=10)
    _configure(connection)
    return connection


@contextmanager
def session_scope():
    """Context manager yielding a connection with automatic commit/rollback."""
    connection = get_connection()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database() -> None:
    """Create tables (idempotent) if they don't already exist, then seed
    demo data on first run. Thread-safe and cheap to call on every CLI
    invocation."""
    global _initialized
    with _init_lock:
        if _initialized:
            return
        with session_scope() as conn:
            schema_sql = config.SCHEMA_PATH.read_text(encoding="utf-8")
            conn.executescript(schema_sql)
        _initialized = True

    from app.database import seed  # local import avoids a circular import
    seed.seed_if_empty()
