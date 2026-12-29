import time
import types

import config
from app.cache import cache_manager as cache_module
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


def test_redis_disabled_flag_skips_connection_attempt_entirely(monkeypatch):
    monkeypatch.setattr(config, "REDIS_DISABLED", True)
    attempted = {"called": False}

    class _FakeRedis:
        def __init__(self, **kwargs):
            attempted["called"] = True

        def ping(self):
            return True

    monkeypatch.setattr(cache_module, "redis_lib", types.SimpleNamespace(Redis=_FakeRedis))

    cache = CacheManager()

    assert attempted["called"] is False
    assert cache.backend_name == "memory"


def test_connect_attempt_is_bounded_even_if_redis_hangs(monkeypatch):
    # Regression test for the real-world bug this fixes: redis-py's
    # socket_connect_timeout does not bound DNS resolution, so a hanging
    # lookup could previously stall every single CLI invocation for
    # several seconds. CacheManager must enforce its own wall-clock bound.
    monkeypatch.setattr(config, "REDIS_DISABLED", False)
    monkeypatch.setattr(config, "REDIS_CONNECT_TIMEOUT_SECONDS", 0.15)

    class _HangingRedis:
        def __init__(self, **kwargs):
            pass

        def ping(self):
            time.sleep(1.0)  # simulate a slow/hanging DNS lookup or connect
            return True

    monkeypatch.setattr(cache_module, "redis_lib", types.SimpleNamespace(Redis=_HangingRedis))

    start = time.monotonic()
    cache = CacheManager()
    elapsed = time.monotonic() - start

    assert cache.backend_name == "memory"
    assert elapsed < 0.5  # must not wait anywhere near the 1s hang


def test_connect_succeeds_quickly_sets_redis_backend(monkeypatch):
    monkeypatch.setattr(config, "REDIS_DISABLED", False)
    monkeypatch.setattr(config, "REDIS_CONNECT_TIMEOUT_SECONDS", 0.3)

    class _FastRedis:
        def __init__(self, **kwargs):
            pass

        def ping(self):
            return True

    monkeypatch.setattr(cache_module, "redis_lib", types.SimpleNamespace(Redis=_FastRedis))

    cache = CacheManager()

    assert cache.backend_name == "redis"
