"""
Audit & DPDP-support tables.

- SecurityEvent: append-only audit trail for every mode. NO raw PII values here — metadata only.
- ConsentRecord: demo consent capture (DPDP notice/consent principle).
- RetentionPolicy: per-dataset-type retention duration (DPDP storage-limitation principle).
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.enums import EventOutcome
from app.db.models.mixins import UUIDMixin


class SecurityEvent(UUIDMixin, Base):
    __tablename__ = "security_events"

    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    # e.g. view_record, export_release, generate_synthetic, run_dp_query, login, logout
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    resource_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    outcome: Mapped[EventOutcome] = mapped_column(
        SAEnum(EventOutcome, native_enum=False, length=20), nullable=False
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.utcnow(), index=True
    )
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    # Optional small, non-sensitive summary, e.g. "5 shown, 3 masked, 4 restricted".
    detail: Mapped[str | None] = mapped_column(String(255), nullable=True)


class ConsentRecord(UUIDMixin, Base):
    __tablename__ = "consent_records"

    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False)
    # A reference to the data subject that is not identifying on its own.
    data_subject_ref: Mapped[str] = mapped_column(String(100), nullable=False)
    purpose: Mapped[str] = mapped_column(String(100), nullable=False)
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.utcnow()
    )


class RetentionPolicy(UUIDMixin, Base):
    __tablename__ = "retention_policies"

    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False)
    dataset_type: Mapped[str] = mapped_column(String(100), nullable=False)
    retention_days: Mapped[int] = mapped_column(Integer, nullable=False)
