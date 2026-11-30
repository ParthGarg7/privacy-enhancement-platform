"""
AccessRequest and PolicyDecisionRecord.

Every time a user asks to view/share/transform data, an AccessRequest is recorded, and the
policy engine writes one PolicyDecisionRecord per field describing the outcome and the reason
(for audit explainability — "why was this field masked?").
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.enums import PolicyDecisionEnum
from app.db.models.mixins import UUIDMixin


class AccessRequest(UUIDMixin, Base):
    __tablename__ = "access_requests"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    # record_id for single-record views (Mode 1); dataset_id for dataset-level ops (Mode 2/3).
    record_id: Mapped[str | None] = mapped_column(
        ForeignKey("dataset_records.id"), nullable=True
    )
    dataset_id: Mapped[str | None] = mapped_column(ForeignKey("datasets.id"), nullable=True)
    purpose: Mapped[str] = mapped_column(String(100), nullable=False)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.utcnow()
    )

    decisions: Mapped[list["PolicyDecisionRecord"]] = relationship(
        back_populates="access_request", cascade="all, delete-orphan"
    )


class PolicyDecisionRecord(UUIDMixin, Base):
    __tablename__ = "policy_decisions"

    access_request_id: Mapped[str] = mapped_column(
        ForeignKey("access_requests.id"), nullable=False
    )
    field_name: Mapped[str] = mapped_column(String(100), nullable=False)
    decision: Mapped[PolicyDecisionEnum] = mapped_column(
        SAEnum(PolicyDecisionEnum, native_enum=False, length=20), nullable=False
    )
    # Human-readable explanation of which rule/policy produced this decision.
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    access_request: Mapped["AccessRequest"] = relationship(back_populates="decisions")
