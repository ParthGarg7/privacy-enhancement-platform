"""User, Role, and the user<->role association."""
from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.mixins import TimestampMixin, UUIDMixin


class User(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "users"

    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False)
    username: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    # Argon2id hash only — never the plaintext password.
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Set only for self-service roles (e.g. Patient): ties this login to the ONE record they
    # may view. Staff accounts leave this null and are instead scoped by role/purpose, not by
    # a single record. Enforced in app/api/datasets.py, not just trusted here.
    # use_alter=True: this FK plus Dataset.uploaded_by -> users.id forms a table cycle
    # (users -> dataset_records -> datasets -> users); without it, SQLAlchemy can't
    # topologically order DROP/CREATE TABLE and warns on every drop_all() in seeding/tests.
    linked_record_id: Mapped[str | None] = mapped_column(
        ForeignKey("dataset_records.id", use_alter=True, name="fk_users_linked_record_id"),
        nullable=True,
    )

    organization: Mapped["Organization"] = relationship(back_populates="users")
    # A user may hold more than one role (many-to-many via user_roles).
    roles: Mapped[list["Role"]] = relationship(
        secondary="user_roles", back_populates="users"
    )

    def __repr__(self) -> str:
        return f"<User {self.username}>"


class Role(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "roles"
    # A role name is unique within an organization (so "Doctor" at one org != another).
    __table_args__ = (UniqueConstraint("org_id", "name", name="uq_role_org_name"),)

    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    organization: Mapped["Organization"] = relationship(back_populates="roles")
    users: Mapped[list["User"]] = relationship(
        secondary="user_roles", back_populates="roles"
    )
    field_permissions: Mapped[list["RoleFieldPermission"]] = relationship(
        back_populates="role", cascade="all, delete-orphan"
    )
    policies: Mapped[list["RolePolicy"]] = relationship(
        back_populates="role", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Role {self.name}>"


class UserRole(Base):
    """Association table linking users and roles (many-to-many)."""
    __tablename__ = "user_roles"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id"), primary_key=True)
