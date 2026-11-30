"""
TransformationJob and TransformationResult.

Mode 2 (sharing) and Mode 3 (synthetic / DP) both create a job, run it, and produce a result
with validation status and metadata (transformations applied, retention, DP epsilon/delta).
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.enums import JobStatus, JobType, ValidationStatus
from app.db.models.mixins import TimestampMixin, UUIDMixin


class TransformationJob(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "transformation_jobs"

    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), nullable=False)
    job_type: Mapped[JobType] = mapped_column(
        SAEnum(JobType, native_enum=False, length=30), nullable=False
    )
    status: Mapped[JobStatus] = mapped_column(
        SAEnum(JobStatus, native_enum=False, length=20), default=JobStatus.PENDING, nullable=False
    )
    requested_by: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    purpose: Mapped[str] = mapped_column(String(100), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    result: Mapped["TransformationResult"] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )


class TransformationResult(UUIDMixin, Base):
    __tablename__ = "transformation_results"

    job_id: Mapped[str] = mapped_column(ForeignKey("transformation_jobs.id"), nullable=False)
    # Path/reference to the produced output file (release candidate / synthetic CSV).
    output_location: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # e.g. {"transformations": ["pseudonymisation","field_removal"], "retention_days": 30,
    #       "dp": {"epsilon": 1.0, "delta": 1e-5}}
    job_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    validation_status: Mapped[ValidationStatus] = mapped_column(
        SAEnum(ValidationStatus, native_enum=False, length=20), nullable=False
    )
    validation_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    job: Mapped["TransformationJob"] = relationship(back_populates="result")
