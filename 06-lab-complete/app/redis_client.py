"""
Kết nối Redis dùng chung cho rate limiter và cost guard.
"""
import redis

from app.config import settings

# Tạo client lúc import nhưng không ping — app vẫn khởi động khi Redis chưa sẵn sàng.
r = redis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=1)


def redis_healthy() -> bool:
    try:
        return bool(r.ping())
    except Exception:
        return False
