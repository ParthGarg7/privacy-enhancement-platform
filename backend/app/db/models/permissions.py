"""
Access-control configuration tables.

RoleFieldPermission -> explicit per-role, per-field action (the precise override).
RolePolicy          -> per-role, per-purpose default ceiling (the fallback when no explicit
                       field permission exists).

Together these drive the policy engine. Both are editable by an Admin through the API
(never via raw SQL), and every change is audited.
"""
from __future__ import annotations

from sqlalchemy import Enum as SAEnum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.enums import FieldAction, RiskLevel
from app.db.models.mixins import UUIDMixin


class RoleFieldPermission(UUIDMixin, Base):
    __tablename__ = "role_field_permissions"

    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id"), nullable=False)
    # Which record shape this applies to, e.g. patient_record / student_record / transaction_record.
    dataset_type: Mapped[str] = mapped_column(String(100), nullable=False)
    field_name: Mapped[str] = mapped_column(String(100), nullable=False)
    action: Mapped[FieldAction] = mapped_column(
        SAEnum(FieldAction, native_enum=False, length=20), nullable=False
    )
    # Optional: only applies when the request's purpose matches (null = any purpose).
    purpose_scope: Mapped[str | None] = mapped_column(String(100), nullable=True)

    role: Mapped["Role"] = relationship(back_populates="field_permissions")


class RolePolicy(UUIDMixin, Base):
    __tablename__ = "role_policies"

    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id"), nullable=False)
    purpose: Mapped[str] = mapped_column(String(100), nullable=False)
    # Highest risk level this role may see by default for this purpose.
    max_risk_level: Mapped[RiskLevel] = mapped_column(
        SAEnum(RiskLevel, native_enum=False, length=20), nullable=False
    )

    role: Mapped["Role"] = relationship(back_populates="policies")
