"""Pydantic models for Mode 3 (synthetic data + differential-privacy analytics)."""
from __future__ import annotations

from pydantic import BaseModel, Field


class SyntheticJobCreate(BaseModel):
    dataset_id: str
    # No user-adjustable row count: we always generate as many synthetic rows as there are real
    # ones, so the two are directly comparable (and there's nothing to misconfigure).


class SyntheticJobOut(BaseModel):
    id: str
    dataset_id: str
    status: str
    row_count: int
    label: str                       # "SYNTHETIC — NOT REAL DATA"
    sample_real: list[dict]          # a few real rows (internal reference)
    sample_synthetic: list[dict]     # the matching generated rows (shareable)
    # Per numeric field: {"real": {mean, median, mode}, "synthetic": {mean, median, mode}} —
    # evidence that generation preserves these three basic statistics.
    numeric_stats: dict[str, dict] = {}


class DPQueryRequest(BaseModel):
    dataset_id: str
    field: str
    operation: str                   # "count_over" | "average"
    threshold: float | None = None   # for count_over: count records with field > threshold
    epsilon: float = Field(default=1.0, gt=0, le=5.0)
    # Public bounds for the "average" operation: values are clamped into [lower, upper]
    # so one record's influence (and the DP noise) is bounded without using the real spread.
    lower: float | None = None
    upper: float | None = None


class DPQueryResult(BaseModel):
    operation: str
    field: str
    noisy_answer: float
    epsilon_spent: float
    epsilon_remaining: float
    mechanism: str = "Laplace"      # the DP mechanism used (SRS: document the implementation)
    delta: float = 0.0              # Laplace gives pure (epsilon, 0)-DP, so delta is 0
    note: str


class DPGroupQueryRequest(BaseModel):
    dataset_id: str
    field: str                       # numeric field to aggregate
    group_by: str                    # categorical field to break the answer down by
    operation: str                   # "count_over" | "average"
    threshold: float | None = None   # for count_over
    epsilon: float = Field(default=1.0, gt=0, le=5.0)
    lower: float | None = None       # public bounds for "average" (clamped)
    upper: float | None = None


class DPGroupQueryResult(BaseModel):
    operation: str
    field: str
    group_by: str
    groups: dict[str, float]         # category value -> noisy answer
    epsilon_spent: float
    epsilon_remaining: float
    mechanism: str = "Laplace"      # the DP mechanism used (SRS: document the implementation)
    delta: float = 0.0              # Laplace gives pure (epsilon, 0)-DP, so delta is 0
    note: str
