import logging
import time

from app.core.config import get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, list[float]] = {}
        self._redis = None
        self._redis_checked = False

    def _client(self):
        if self._redis_checked:
            return self._redis
        self._redis_checked = True
        url = get_settings().redis_url
        if not url:
            return None
        try:
            import redis

            self._redis = redis.Redis.from_url(url, socket_connect_timeout=0.3)
            self._redis.ping()
        except Exception:
            logger.warning("redis unavailable; auth rate limit is per process")
            self._redis = None
        return self._redis

    def hit(self, key: str, limit: int, window_seconds: int) -> None:
        client = self._client()
        if client is not None:
            redis_key = f"rl:{key}"
            try:
                count = int(client.incr(redis_key))
                if count == 1:
                    client.expire(redis_key, window_seconds)
                if count > limit:
                    raise AppError("rate_limited", "Too many attempts. Try again shortly.", 429)
                return
            except AppError:
                raise
            except Exception:
                logger.warning("redis rate limit failed; using process memory")
        now = time.monotonic()
        recent = [stamp for stamp in self._hits.get(key, []) if now - stamp < window_seconds]
        if len(recent) >= limit:
            raise AppError("rate_limited", "Too many attempts. Try again shortly.", 429)
        recent.append(now)
        self._hits[key] = recent


rate_limiter = RateLimiter()
