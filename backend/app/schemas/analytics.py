"""Pydantic models for Mode 3 (synthetic data + differential-privacy analytics)."""
from __future__ import annotations

from pydantic import BaseModel, Field


class SyntheticJobCreate(BaseModel):
    dataset_id: str
    count: int = Field(default=25, ge=1, le=1000)


class SyntheticJobOut(BaseModel):
    id: str
    dataset_id: str
    status: str
    row_count: int
    label: str                       # "SYNTHETIC — NOT REAL DATA"
    sample_real: list[dict]          # a couple of real rows (shape reference)
    sample_synthetic: list[dict]     # a couple of generated rows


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
    note: str
