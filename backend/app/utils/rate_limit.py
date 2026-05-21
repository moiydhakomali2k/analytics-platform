import redis.asyncio as aioredis

from app.core.config import get_settings
from app.core.exceptions import RateLimitError

settings = get_settings()
_redis: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _redis


async def check_rate_limit(key: str, limit: int, window_seconds: int = 60) -> None:
    try:
        r = await get_redis()
        current_key = f"rl:{key}"
        count = await r.incr(current_key)
        if count == 1:
            await r.expire(current_key, window_seconds)
        if count > limit:
            raise RateLimitError()
    except RateLimitError:
        raise
    except Exception:
        pass  # fail open if redis unavailable
