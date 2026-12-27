import time

from app.cache.cache_manager import CacheManager


def test_falls_back_to_memory_backend(fresh_cache):
    assert fresh_cache.backend_name == "memory"


def test_set_and_get_json_roundtrip(fresh_cache):
    fresh_cache.set_json("key:1", {"a": 1, "b": [1, 2, 3]})
    assert fresh_cache.get_json("key:1") == {"a": 1, "b": [1, 2, 3]}


def test_missing_key_returns_none(fresh_cache):
    assert fresh_cache.get_json("does:not:exist") is None


def test_ttl_expiry(fresh_cache):
    fresh_cache.set_json("short:lived", {"v": 1}, ttl_seconds=1)
    assert fresh_cache.get_json("short:lived") == {"v": 1}

    # simulate time passing without a real 1s sleep in the test suite
    fresh_cache._memory._store["short:lived"] = (
        fresh_cache._memory._store["short:lived"][0],
        time.monotonic() - 1,
    )
    assert fresh_cache.get_json("short:lived") is None


def test_invalidate_prefix_clears_matching_keys_only(fresh_cache):
    fresh_cache.set_json("media:list", [1, 2, 3])
    fresh_cache.set_json("media:top_rated:10", [4, 5])
    fresh_cache.set_json("other:key", "untouched")

    fresh_cache.invalidate_prefix("media:")

    assert fresh_cache.get_json("media:list") is None
    assert fresh_cache.get_json("media:top_rated:10") is None
    assert fresh_cache.get_json("other:key") == "untouched"


def test_singleton_instance_returns_same_object(monkeypatch):
    monkeypatch.setattr(CacheManager, "_connect_redis", lambda self: None)
    CacheManager._instance = None
    first = CacheManager.instance()
    second = CacheManager.instance()
    assert first is second
    CacheManager._instance = None
