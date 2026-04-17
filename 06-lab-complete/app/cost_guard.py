"""
Cost Guard — Bảo vệ budget LLM theo tháng.

Mỗi user có budget $10/tháng.
Tracking trong Redis (hoặc in-memory fallback).
Reset đầu tháng tự động qua TTL.
"""
import time
import logging
from datetime import datetime

from fastapi import HTTPException

from app.config import settings

logger = logging.getLogger(__name__)

PRICE_PER_1K_INPUT = 0.00015   # GPT-4o-mini input
PRICE_PER_1K_OUTPUT = 0.0006   # GPT-4o-mini output
MONTHLY_BUDGET_USD = 10.0

# Try Redis
_redis = None
_memory_cost: dict[str, float] = {}

try:
    import redis as _redis_lib
    if settings.redis_url:
        _redis = _redis_lib.from_url(settings.redis_url, decode_responses=True)
        _redis.ping()
        logger.info("Cost guard: using Redis")
except Exception:
    logger.warning("Cost guard: Redis unavailable, using in-memory")


def _month_key(user_id: str) -> str:
    month = datetime.now().strftime("%Y-%m")
    return f"budget:{user_id}:{month}"


def check_budget(user_id: str) -> None:
    """
    Kiểm tra user còn budget không.
    Raise 402 nếu vượt $10/tháng.
    """
    key = _month_key(user_id)
    if _redis:
        current = float(_redis.get(key) or 0)
    else:
        current = _memory_cost.get(key, 0.0)

    if current >= MONTHLY_BUDGET_USD:
        raise HTTPException(
            status_code=402,
            detail={
                "error": "Monthly budget exceeded",
                "used_usd": round(current, 4),
                "budget_usd": MONTHLY_BUDGET_USD,
                "resets_at": "1st of next month",
            },
        )


def record_usage(user_id: str, input_tokens: int, output_tokens: int) -> float:
    """Ghi nhận chi phí sau khi gọi LLM. Returns cost USD."""
    cost = (input_tokens / 1000) * PRICE_PER_1K_INPUT + \
           (output_tokens / 1000) * PRICE_PER_1K_OUTPUT
    key = _month_key(user_id)

    if _redis:
        new_total = _redis.incrbyfloat(key, cost)
        # TTL 32 ngày để cover hết tháng
        _redis.expire(key, 32 * 24 * 3600)
    else:
        _memory_cost[key] = _memory_cost.get(key, 0.0) + cost
        new_total = _memory_cost[key]

    logger.info(f"Cost: user={user_id} +${cost:.6f} total=${new_total:.4f}/{MONTHLY_BUDGET_USD}")
    return cost
