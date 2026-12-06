"""Pydantic models for Mode 2 (privacy-preserving sharing)."""
from __future__ import annotations

from pydantic import BaseModel, EmailStr


class FieldPlanItem(BaseModel):
    """One field's transformation choice in a release plan."""
    action: str                       # keep | pseudonymise | remove | generalize
    readable: bool | None = None      # pseudonymise: readable token vs hash
    bucket_size: int | None = None    # generalize: band width


class ScenarioOut(BaseModel):
    """A Mode 2 sharing scenario (a real-world purpose with a default field plan)."""
    id: str
    name: str
    purpose: str
    description: str


class SharePreviewField(BaseModel):
    field_name: str
    risk_level: str
    entity_types: list[str]
    suggested_action: str
    sample_value: str                 # a sample value (from the first record) for context


class SharePreviewOut(BaseModel):
    dataset_id: str
    dataset_type: str
    record_count: int
    fields: list[SharePreviewField]


class ShareEmailRequest(BaseModel):
    """Body for POST /api/sharing/jobs/{id}/email — send the release CSV to this address."""
    recipient_email: EmailStr


class ShareJobCreate(BaseModel):
    dataset_id: str
    purpose: str = "campus_placement"
    field_plan: dict[str, FieldPlanItem]


class ShareJobOut(BaseModel):
    id: str
    dataset_id: str
    status: str
    purpose: str
    validation_status: str
    validation_notes: str
    record_count: int
    metadata: dict
    # Small before/after preview (first row) so the UI can show the transformation.
    sample_before: dict
    sample_after: dict
