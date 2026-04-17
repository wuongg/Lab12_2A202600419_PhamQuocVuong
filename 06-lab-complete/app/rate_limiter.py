"""
Redis-backed Rate Limiter — Sliding Window

Giới hạn số request mỗi user trong 60 giây.
Dùng Redis để hoạt động đúng khi scale nhiều instances.
"""
import time
import logging
from collections import defaultdict, deque

from fastapi import HTTPException

from app.config import settings

logger = logging.getLogger(__name__)

# Fallback in-memory khi không có Redis
_windows: dict[str, deque] = defaultdict(deque)

# Try Redis
_redis = None
try:
    import redis as _redis_lib
    if settings.redis_url:
        _redis = _redis_lib.from_url(settings.redis_url, decode_responses=True)
        _redis.ping()
        logger.info("Rate limiter: using Redis")
except Exception:
    logger.warning("Rate limiter: Redis unavailable, using in-memory (not scalable)")


def check_rate_limit(key: str) -> None:
    """
    Sliding window rate limiter.
    Raise 429 nếu vượt quá settings.rate_limit_per_minute req/min.
    """
    limit = settings.rate_limit_per_minute
    window = 60  # seconds

    if _redis:
        _check_redis(key, limit, window)
    else:
        _check_memory(key, limit, window)


def _check_redis(key: str, limit: int, window: int) -> None:
    """Redis sliding window using sorted set."""
    now = time.time()
    redis_key = f"rl:{key}"
    pipe = _redis.pipeline()
    pipe.zremrangebyscore(redis_key, 0, now - window)
    pipe.zcard(redis_key)
    pipe.zadd(redis_key, {str(now): now})
    pipe.expire(redis_key, window + 1)
    results = pipe.execute()
    count = results[1]  # count before adding current request
    if count >= limit:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded: {limit} req/min",
            headers={"Retry-After": str(window)},
        )


def _check_memory(key: str, limit: int, window: int) -> None:
    """In-memory sliding window."""
    now = time.time()
    dq = _windows[key]
    while dq and dq[0] < now - window:
        dq.popleft()
    if len(dq) >= limit:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded: {limit} req/min",
            headers={"Retry-After": str(window)},
        )
    dq.append(now)
