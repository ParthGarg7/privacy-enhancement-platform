"""Organization model — the tenant that owns users, roles, datasets, and rules."""
from __future__ import annotations

from sqlalchemy import Enum as SAEnum, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.enums import DomainType
from app.db.models.mixins import TimestampMixin, UUIDMixin


class Organization(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # domain_type decides which seed rules/roles/records apply (hospital/university/banking).
    domain_type: Mapped[DomainType] = mapped_column(
        SAEnum(DomainType, native_enum=False, length=20), nullable=False
    )
    # Shared signup key: a new member must present this to register under this institution.
    # Admins are provisioned separately and cannot be self-registered.
    registration_key: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Relationships (back-populated from the child models).
    users: Mapped[list["User"]] = relationship(back_populates="organization")
    roles: Mapped[list["Role"]] = relationship(back_populates="organization")
    datasets: Mapped[list["Dataset"]] = relationship(back_populates="organization")

    def __repr__(self) -> str:  # helpful in logs / shell
        return f"<Organization {self.name} ({self.domain_type})>"
