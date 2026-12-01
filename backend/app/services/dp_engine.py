"""
Mode 3 (part B) — differential privacy for aggregate queries.

Answer COUNT / AVERAGE questions over a dataset with calibrated Laplace noise, so the result
is useful in aggregate but no single record can be reverse-engineered. A per-user+dataset
privacy BUDGET (total epsilon) is tracked; once spent, further queries are refused — this stops
an attacker from averaging away the noise with many repeated queries.

Budget state lives in Redis when available, else an in-process fallback (fine for a demo; it
just resets when the server restarts).
"""
from __future__ import annotations

import math
import random

from app.core.redis_client import get_redis

# Total privacy budget (epsilon) allowed per user+dataset before queries are refused.
TOTAL_EPSILON_BUDGET = 5.0

# In-process fallback when Redis is unavailable: {budget_key: spent_epsilon}.
_local_budget: dict[str, float] = {}


def _laplace(scale: float) -> float:
    """Draw a sample from Laplace(0, scale) using the inverse-CDF method."""
    u = random.random() - 0.5
    return -scale * math.copysign(1.0, u) * math.log(1 - 2 * abs(u))


def dp_count(true_count: int, epsilon: float) -> int:
    """Noisy count. Sensitivity of a count is 1, so noise scale = 1/epsilon."""
    noisy = true_count + _laplace(1.0 / epsilon)
    return max(0, round(noisy))


def dp_average(values: list[float], epsilon: float, value_range: float | None = None) -> float:
    """
    Noisy average. The sensitivity of a mean over n records is about range/n, so we add
    Laplace noise at that scale. Returns the noisy mean (None-safe: 0.0 for empty input).
    """
    if not values:
        return 0.0
    n = len(values)
    true_mean = sum(values) / n
    rng = value_range if value_range is not None else (max(values) - min(values)) or 1.0
    sensitivity = rng / n
    return round(true_mean + _laplace(sensitivity / epsilon), 2)


def _budget_key(user_id: str, dataset_id: str) -> str:
    return f"dpbudget:{user_id}:{dataset_id}"


def get_spent(user_id: str, dataset_id: str) -> float:
    """How much epsilon this user has already spent on this dataset."""
    key = _budget_key(user_id, dataset_id)
    client = get_redis()
    if client is not None:
        try:
            val = client.get(key)
            return float(val) if val else 0.0
        except Exception:
            pass
    return _local_budget.get(key, 0.0)


def try_spend(user_id: str, dataset_id: str, epsilon: float) -> tuple[bool, float]:
    """
    Attempt to spend `epsilon` of budget. Returns (allowed, remaining_after).
    Refuses (and spends nothing) if it would exceed TOTAL_EPSILON_BUDGET.
    """
    key = _budget_key(user_id, dataset_id)
    spent = get_spent(user_id, dataset_id)
    if spent + epsilon > TOTAL_EPSILON_BUDGET:
        return False, max(0.0, TOTAL_EPSILON_BUDGET - spent)

    new_spent = spent + epsilon
    client = get_redis()
    if client is not None:
        try:
            client.set(key, new_spent)
        except Exception:
            _local_budget[key] = new_spent
    else:
        _local_budget[key] = new_spent
    return True, TOTAL_EPSILON_BUDGET - new_spent
