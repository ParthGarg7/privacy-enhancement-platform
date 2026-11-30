"""Dataset and DatasetRecord models.

A DatasetRecord stores each row as a JSON blob (`raw_data`) rather than fixed columns, so the
one schema serves three very different record shapes (patient / student / transaction) without
per-domain tables.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.enums import SourceType
from app.db.models.mixins import TimestampMixin, UUIDMixin


class Dataset(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "datasets"

    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    dataset_type: Mapped[str] = mapped_column(String(100), nullable=False)
    source_type: Mapped[SourceType] = mapped_column(
        SAEnum(SourceType, native_enum=False, length=20), nullable=False
    )
    uploaded_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    # DPDP storage-limitation: when this dataset should be deleted/reviewed. Null = no expiry set.
    retention_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    organization: Mapped["Organization"] = relationship(back_populates="datasets")
    records: Mapped[list["DatasetRecord"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Dataset {self.name} type={self.dataset_type}>"


class DatasetRecord(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "dataset_records"

    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), nullable=False)
    # The actual row, e.g. {"full_name": "...", "aadhaar_number": "...", ...}
    raw_data: Mapped[dict] = mapped_column(JSON, nullable=False)

    dataset: Mapped["Dataset"] = relationship(back_populates="records")
    detections: Mapped[list["Detection"]] = relationship(
        back_populates="record", cascade="all, delete-orphan"
    )
