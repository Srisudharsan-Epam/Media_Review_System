import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
import app.database.connection as connection
from app.cache.cache_manager import CacheManager


@pytest.fixture()
def temp_db(tmp_path, monkeypatch):
    """Point the whole app at a throwaway SQLite file for the duration of
    one test, and reset the module-level 'already initialized' flag so
    initialize_database() actually (re)builds the schema each time."""
    db_path = tmp_path / "test_media_review.db"
    monkeypatch.setattr(config, "DB_PATH", db_path)
    monkeypatch.setattr(connection, "_initialized", False)
    connection.initialize_database()
    yield db_path


@pytest.fixture()
def temp_session_file(tmp_path, monkeypatch):
    session_path = tmp_path / ".media_review_session.json"
    monkeypatch.setattr(config, "SESSION_FILE", session_path)
    yield session_path


@pytest.fixture()
def fresh_cache(monkeypatch):
    """A CacheManager instance that never talks to a real Redis server,
    regardless of what's running in the sandbox, so cache tests exercise
    the in-memory fallback deterministically."""
    monkeypatch.setattr(CacheManager, "_connect_redis", lambda self: None)
    cache = CacheManager()
    yield cache
