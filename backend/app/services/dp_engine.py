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


def dp_average(
    values: list[float],
    epsilon: float,
    lower: float | None = None,
    upper: float | None = None,
) -> float:
    """
    Noisy average with bounded sensitivity.

    DP must know how much a single record can move the mean; that depends on the value range.
    If PUBLIC bounds [lower, upper] are supplied, each value is first CLAMPED into that range and
    the sensitivity is (upper - lower) / n -- this reveals nothing about the real spread of the
    data. If no bounds are supplied we fall back to the data's own min/max (convenient, but using
    the real spread leaks a little information, so public bounds are preferred in real use).
    None-safe: returns 0.0 for empty input.
    """
    if not values:
        return 0.0
    n = len(values)
    if lower is not None and upper is not None:
        if upper < lower:
            lower, upper = upper, lower
        clamped = [min(max(v, lower), upper) for v in values]
        rng = (upper - lower) or 1.0
    else:
        clamped = values
        rng = (max(values) - min(values)) or 1.0
    true_mean = sum(clamped) / n
    sensitivity = rng / n
    noisy = true_mean + _laplace(sensitivity / epsilon)
    # Post-processing a DP output is "free" (costs no privacy budget): clamp the noisy mean back
    # into the public bounds so the answer stays plausible (e.g. a balance can't be negative).
    if lower is not None and upper is not None:
        noisy = min(max(noisy, lower), upper)
    # float() guards against int bounds making the clamped result an int (round(int, 2) -> int).
    return round(float(noisy), 2)


def dp_group_aggregate(
    groups: dict[str, list[float]],
    epsilon: float,
    operation: str,
    lower: float | None = None,
    upper: float | None = None,
    threshold: float = 0.0,
) -> dict[str, float]:
    """
    Differentially private aggregate PER GROUP (e.g. average amount per merchant category).

    Groups are disjoint (each record is in exactly one group), so by the PARALLEL COMPOSITION
    property of differential privacy the whole breakdown costs epsilon ONCE, not epsilon per
    group. Each group's answer gets its own independent Laplace noise.
    """
    out: dict[str, float] = {}
    for key, values in groups.items():
        if operation == "average":
            out[key] = dp_average(values, epsilon, lower, upper)
        elif operation == "count_over":
            true_count = sum(1 for v in values if v > threshold)
            out[key] = float(dp_count(true_count, epsilon))
        else:
            raise ValueError("operation must be 'average' or 'count_over'")
    return out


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
