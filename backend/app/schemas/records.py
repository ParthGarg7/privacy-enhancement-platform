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


class PatientIntakeCreate(BaseModel):
    """Front-desk registration fields a Receptionist fills in at admission.

    Only identity/admission details are collected here — clinical and billing fields are
    outside the Receptionist's view permissions (see role_field_permissions.json) and are
    left for the relevant staff to record later, mirroring the same separation of duties
    enforced when viewing records.
    """
    full_name: str
    date_of_birth: str   # ISO date, e.g. "1990-05-12"
    gender: str
    phone: str
    email: str
    aadhaar_number: str
    emergency_contact: str
    room_ward: str
    admission_date: str | None = None  # ISO date; defaults to today if omitted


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
