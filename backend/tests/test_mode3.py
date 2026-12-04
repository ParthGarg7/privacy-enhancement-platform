"""Unit tests for Mode 3: synthetic data generation and differential privacy."""
from __future__ import annotations

from app.services.synthetic_data import generate_synthetic
from app.services import dp_engine


# ---- Synthetic data ----
def _sample_records(n=40):
    import random
    cats = ["UPI Transfer", "NEFT", "ATM Withdrawal"]
    rows = []
    for i in range(n):
        rows.append({
            "account_holder": f"Real Person {i}",
            "account_number": "".join(str(random.randint(0, 9)) for _ in range(16)),
            "transaction_type": random.choice(cats),
            "amount": f"₹{random.randint(1, 50) * 100:,}",
        })
    return rows


def test_synthetic_returns_requested_count_and_fields():
    real = _sample_records()
    syn = generate_synthetic(real, 15)
    assert len(syn) == 15
    assert set(syn[0].keys()) == set(real[0].keys())


def test_synthetic_breaks_pii_linkage():
    real = _sample_records()
    syn = generate_synthetic(real, 30)
    real_names = {r["account_holder"] for r in real}
    real_accts = {r["account_number"] for r in real}
    # Synthetic PII should not copy real values.
    assert all(s["account_holder"] not in real_names for s in syn)
    assert all(s["account_number"] not in real_accts for s in syn)


def test_synthetic_preserves_categories():
    real = _sample_records()
    allowed = {r["transaction_type"] for r in real}
    syn = generate_synthetic(real, 50)
    # Every synthetic category must be one that existed in the real data.
    assert all(s["transaction_type"] in allowed for s in syn)


# ---- Differential privacy ----
def test_dp_count_is_near_true_value():
    # With modest epsilon, noisy count should be in a sane neighbourhood of the truth.
    results = [dp_engine.dp_count(100, epsilon=1.0) for _ in range(200)]
    avg = sum(results) / len(results)
    assert 90 < avg < 110  # noise averages out around the true value


def test_dp_average_runs():
    val = dp_engine.dp_average([10.0, 20.0, 30.0, 40.0], epsilon=1.0)
    assert isinstance(val, float)


def test_budget_refuses_when_exhausted():
    u, d = "user-x", "ds-x"
    # Spend the whole budget.
    ok, _ = dp_engine.try_spend(u, d, dp_engine.TOTAL_EPSILON_BUDGET)
    assert ok
    # Next query should be refused.
    ok2, remaining = dp_engine.try_spend(u, d, 0.5)
    assert ok2 is False
    assert remaining <= 0.01


def test_dp_group_aggregate_returns_one_answer_per_group():
    groups = {"UPI Transfer": [100.0, 200.0, 300.0], "NEFT": [1000.0, 2000.0]}
    out = dp_engine.dp_group_aggregate(
        groups, epsilon=1.0, operation="average", lower=0, upper=5000
    )
    assert set(out.keys()) == {"UPI Transfer", "NEFT"}
    assert all(isinstance(v, float) for v in out.values())
