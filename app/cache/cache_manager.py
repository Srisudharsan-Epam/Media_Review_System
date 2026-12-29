"""
Caching layer for frequently accessed reads (top-rated list, title search,
single-media lookups).

Tries to use a real Redis server via redis-py. If the `redis` package
isn't installed, or a server isn't reachable, it transparently falls back
to a thread-safe in-memory TTL cache so the rest of the application never
needs to know (or care) which backend is actually serving a given read.
"""
import json
import threading
import time
from typing import Any, Optional

import config

try:
    import redis as redis_lib
except ImportError:  # pragma: no cover - exercised when redis isn't installed
    redis_lib = None


class _InMemoryCache:
    """Minimal TTL cache used when Redis is unavailable. Safe for use from
    multiple threads within a single process (cross-process callers each
    get their own instance, same as a fresh Redis miss would behave)."""

    def __init__(self):
        self._store = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> Optional[str]:
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            value, expires_at = entry
            if expires_at is not None and time.monotonic() > expires_at:
                del self._store[key]
                return None
            return value

    def set(self, key: str, value: str, ttl_seconds: Optional[int]) -> None:
        with self._lock:
            expires_at = time.monotonic() + ttl_seconds if ttl_seconds else None
            self._store[key] = (value, expires_at)

    def delete_prefix(self, prefix: str) -> None:
        with self._lock:
            for key in [k for k in self._store if k.startswith(prefix)]:
                del self._store[key]

    def flush(self) -> None:
        with self._lock:
            self._store.clear()


class CacheManager:
    """Facade used by services. `get_json`/`set_json` handle (de)serialization
    so callers can cache arbitrary dict/list payloads."""

    _instance = None
    _instance_lock = threading.Lock()

    def __init__(self):
        self.backend_name = "memory"
        self._redis = None
        self._memory = _InMemoryCache()
        self._connect_redis()

    def _connect_redis(self) -> None:
        if redis_lib is None or config.REDIS_DISABLED:
            return

        # redis-py's socket_connect_timeout only bounds the TCP connect
        # step -- it does NOT bound the DNS lookup (getaddrinfo) that
        # happens first, so a slow/hanging resolver can make this attempt
        # take several seconds regardless of that setting. Running the
        # attempt on a background thread and giving up at the join()
        # deadline enforces a hard wall-clock bound ourselves. The thread
        # is a daemon: if it's still stuck past our deadline we simply stop
        # waiting on it and move on -- it dies with the process.
        result = {}

        def _attempt():
            try:
                client = redis_lib.Redis(
                    host=config.REDIS_HOST,
                    port=config.REDIS_PORT,
                    db=config.REDIS_DB,
                    socket_connect_timeout=config.REDIS_CONNECT_TIMEOUT_SECONDS,
                    socket_timeout=config.REDIS_CONNECT_TIMEOUT_SECONDS,
                )
                client.ping()
                result["client"] = client
            except Exception:
                # Covers redis.exceptions.ConnectionError/TimeoutError and
                # any other transport issue -- caching degrades gracefully
                # rather than taking the CLI down.
                pass

        thread = threading.Thread(target=_attempt, daemon=True)
        thread.start()
        thread.join(timeout=config.REDIS_CONNECT_TIMEOUT_SECONDS)

        client = result.get("client")
        if client is not None:
            self._redis = client
            self.backend_name = "redis"
        else:
            self._redis = None
            self.backend_name = "memory"

    @classmethod
    def instance(cls) -> "CacheManager":
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def get_json(self, key: str) -> Optional[Any]:
        raw = self._get_raw(key)
        return json.loads(raw) if raw is not None else None

    def set_json(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        ttl_seconds = ttl_seconds if ttl_seconds is not None else config.CACHE_DEFAULT_TTL_SECONDS
        self._set_raw(key, json.dumps(value), ttl_seconds)

    def invalidate_prefix(self, prefix: str) -> None:
        if self._redis is not None:
            try:
                for key in self._redis.scan_iter(f"{prefix}*"):
                    self._redis.delete(key)
                return
            except Exception:
                self._fallback_to_memory()
        self._memory.delete_prefix(prefix)

    def _get_raw(self, key: str) -> Optional[str]:
        if self._redis is not None:
            try:
                value = self._redis.get(key)
                return value.decode("utf-8") if value is not None else None
            except Exception:
                self._fallback_to_memory()
        return self._memory.get(key)

    def _set_raw(self, key: str, value: str, ttl_seconds: Optional[int]) -> None:
        if self._redis is not None:
            try:
                self._redis.set(key, value, ex=ttl_seconds)
                return
            except Exception:
                self._fallback_to_memory()
        self._memory.set(key, value, ttl_seconds)

    def _fallback_to_memory(self) -> None:
        self._redis = None
        self.backend_name = "memory"
