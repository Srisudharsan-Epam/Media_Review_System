"""
Central configuration for the Media Review System.
Values can be overridden with environment variables so the app behaves
the same way whether it's run locally, in CI, or in a container.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# --- Database -----------------------------------------------------------
DB_PATH = Path(os.environ.get("MEDIA_REVIEW_DB", str(BASE_DIR / "data" / "media_review.db")))
SCHEMA_PATH = BASE_DIR / "app" / "database" / "schema.sql"

# --- Redis cache ----------------------------------------------------------
REDIS_HOST = os.environ.get("MEDIA_REVIEW_REDIS_HOST", "localhost")
REDIS_PORT = int(os.environ.get("MEDIA_REVIEW_REDIS_PORT", "6379"))
REDIS_DB = int(os.environ.get("MEDIA_REVIEW_REDIS_DB", "0"))
CACHE_DEFAULT_TTL_SECONDS = int(os.environ.get("MEDIA_REVIEW_CACHE_TTL", "60"))

# Set to "1"/"true" to skip the Redis connection attempt entirely and go
# straight to the in-memory cache -- useful when you know no Redis server
# is running and don't want to pay even the bounded connect-attempt cost.
REDIS_DISABLED = os.environ.get("MEDIA_REVIEW_DISABLE_REDIS", "").strip().lower() in ("1", "true", "yes")

# Hard wall-clock budget (seconds) for the *entire* connection attempt,
# including DNS resolution of REDIS_HOST. redis-py's socket_connect_timeout
# only bounds the TCP connect step, not the getaddrinfo() call that
# precedes it -- on some networks (VPNs, slow DNS) that lookup alone can
# take several seconds per attempt, which is otherwise invisible to this
# setting. CacheManager enforces this bound itself with a watchdog thread.
REDIS_CONNECT_TIMEOUT_SECONDS = float(os.environ.get("MEDIA_REVIEW_REDIS_CONNECT_TIMEOUT", "0.3"))

# --- Auth / sessions ------------------------------------------------------
SESSION_FILE = Path(os.environ.get("MEDIA_REVIEW_SESSION_FILE", str(BASE_DIR / ".media_review_session.json")))
SESSION_TTL_HOURS = int(os.environ.get("MEDIA_REVIEW_SESSION_TTL_HOURS", "24"))

# --- Concurrency ------------------------------------------------------
BULK_REVIEW_MAX_WORKERS = int(os.environ.get("MEDIA_REVIEW_BULK_WORKERS", "8"))

# --- Misc -----------------------------------------------------------------
TOP_RATED_LIMIT = int(os.environ.get("MEDIA_REVIEW_TOP_LIMIT", "10"))
RECOMMEND_LIMIT = int(os.environ.get("MEDIA_REVIEW_RECOMMEND_LIMIT", "5"))

LOG_DIR = BASE_DIR / "logs"
