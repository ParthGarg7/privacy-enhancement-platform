"""Pydantic response models for datasets and the Mode 1 record view."""
from __future__ import annotations

from pydantic import BaseModel


class DatasetOut(BaseModel):
    id: str
    name: str
    dataset_type: str
    record_count: int


class RecordSummary(BaseModel):
    """Lightweight record listing (a label + id), no sensitive values."""
    id: str
    label: str  # a non-sensitive label, e.g. the record's id-like field


class RenderedFieldOut(BaseModel):
    field_name: str
    display_value: str
    decision: str   # allow | mask | restrict | deny
    risk_level: str
    reason: str


class RecordViewOut(BaseModel):
    record_id: str
    dataset_type: str
    domain_type: str
    purpose: str
    viewer_roles: list[str]
    fields: list[RenderedFieldOut]
    summary: dict[str, int]
