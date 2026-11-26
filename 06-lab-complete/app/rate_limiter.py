"""
Rate limiting (tiêu chí 7) — sliding window trên Redis sorted set.
"""
import time

from fastapi import HTTPException

from app.config import settings
from app.redis_client import r


def check_rate_limit(key: str) -> None:
    now = time.time()
    window = 60.0
    limit = settings.rate_limit_per_minute
    redis_key = f"rate:{key}"

    pipe = r.pipeline()
    pipe.zremrangebyscore(redis_key, 0, now - window)
    pipe.zcard(redis_key)
    _, count = pipe.execute()

    if count >= limit:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": "60"},
        )

    member = f"{now}:{count}"
    pipe = r.pipeline()
    pipe.zadd(redis_key, {member: now})
    pipe.expire(redis_key, int(window) + 1)
    pipe.execute()
