"""
Cost guard (tiêu chí 8) — cộng dồn chi phí LLM trong Redis.
"""
import time

from fastapi import HTTPException

from app.config import settings
from app.redis_client import r

PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006


def _budget_key() -> str:
    day = time.strftime("%Y-%m-%d")
    return f"budget:daily:{day}"


def _current_spend() -> float:
    try:
        return float(r.get(_budget_key()) or 0.0)
    except Exception:
        return 0.0


def check_budget() -> None:
    """Gọi TRƯỚC khi gọi LLM. Hết budget → raise HTTPException(status_code=402)."""
    budget = min(settings.daily_budget_usd, settings.monthly_budget_usd)
    if _current_spend() >= budget:
        raise HTTPException(status_code=402, detail="Budget exceeded")


def record_cost(input_tokens: int, output_tokens: int) -> float:
    """Gọi SAU khi gọi LLM. Cộng chi phí của request vào tổng, trả về chi phí request."""
    cost = (input_tokens / 1000.0) * PRICE_INPUT_PER_1K + (
        output_tokens / 1000.0
    ) * PRICE_OUTPUT_PER_1K
    try:
        r.incrbyfloat(_budget_key(), cost)
        r.expire(_budget_key(), 48 * 3600)
    except Exception:
        pass
    return cost
