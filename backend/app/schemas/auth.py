"""Pydantic request/response models for authentication endpoints."""
from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    """Payload to create a new user account under an existing organization."""
    org_id: str
    username: str = Field(min_length=3, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=200)
    # Optional role names to assign at creation (must already exist in the org).
    role_names: list[str] = Field(default_factory=list)


class LoginRequest(BaseModel):
    """Login with username OR email, plus password."""
    username_or_email: str
    password: str


class SignupRequest(BaseModel):
    """
    Self-registration under an institution. Requires the institution's shared key, and the
    chosen role must not be an admin role (admins are provisioned separately).
    """
    org_id: str
    username: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=200)
    role_name: str
    registration_key: str


class TokenResponse(BaseModel):
    """Returned on successful login/refresh."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    """Public view of a user (never includes the password hash)."""
    id: str
    org_id: str
    username: str
    # Plain str (not EmailStr): auto-generated signup emails use a reserved internal domain.
    email: str
    full_name: str
    is_active: bool
    roles: list[str]
    domain_type: str            # hospital | university | banking — the UI routes on this
    organization: str

    @classmethod
    def from_model(cls, user) -> "UserOut":
        return cls(
            id=user.id,
            org_id=user.org_id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            is_active=user.is_active,
            roles=[r.name for r in user.roles],
            domain_type=user.organization.domain_type.value if user.organization else "",
            organization=user.organization.name if user.organization else "",
        )
