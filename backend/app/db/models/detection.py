"""
Detection, RiskRule, and RiskLabel models.

- Detection: output of the PII detection service. Stores entity TYPE/location/confidence only,
  never the raw matched value, so the detection table itself cannot leak PII.
- RiskRule: the configurable rule engine's rules (admin-editable, seeded per domain).
- RiskLabel: the result of applying a RiskRule to a Detection (cached so rules aren't
  re-evaluated on every read).
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum as SAEnum, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.models.enums import FieldAction, MatchType, RiskLevel
from app.db.base import Base
from app.db.models.mixins import UUIDMixin


class Detection(UUIDMixin, Base):
    __tablename__ = "detections"

    record_id: Mapped[str] = mapped_column(ForeignKey("dataset_records.id"), nullable=False)
    field_name: Mapped[str] = mapped_column(String(100), nullable=False)
    # e.g. PERSON, EMAIL, PHONE, AADHAAR, PAN, ACCOUNT_NUMBER
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    # NER confidence (0..1); null for deterministic regex matches.
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.utcnow()
    )

    record: Mapped["DatasetRecord"] = relationship(back_populates="detections")
    risk_label: Mapped["RiskLabel"] = relationship(
        back_populates="detection", uselist=False, cascade="all, delete-orphan"
    )


class RiskRule(UUIDMixin, Base):
    __tablename__ = "risk_rules"

    # org_id null = a global default rule shared by all orgs of this domain_type.
    org_id: Mapped[str | None] = mapped_column(ForeignKey("organizations.id"), nullable=True)
    domain_type: Mapped[str] = mapped_column(String(20), nullable=False)
    match_type: Mapped[MatchType] = mapped_column(
        SAEnum(MatchType, native_enum=False, length=20), nullable=False
    )
    match_value: Mapped[str] = mapped_column(String(200), nullable=False)
    risk_level: Mapped[RiskLevel] = mapped_column(
        SAEnum(RiskLevel, native_enum=False, length=20), nullable=False
    )
    default_action: Mapped[FieldAction] = mapped_column(
        SAEnum(FieldAction, native_enum=False, length=20), nullable=False
    )
    # Admin can disable a rule without deleting it (keeps audit history intact).
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class RiskLabel(UUIDMixin, Base):
    __tablename__ = "risk_labels"

    detection_id: Mapped[str] = mapped_column(ForeignKey("detections.id"), nullable=False)
    rule_id: Mapped[str | None] = mapped_column(ForeignKey("risk_rules.id"), nullable=True)
    risk_level: Mapped[RiskLevel] = mapped_column(
        SAEnum(RiskLevel, native_enum=False, length=20), nullable=False
    )

    detection: Mapped["Detection"] = relationship(back_populates="risk_label")
