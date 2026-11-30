"""
Security primitives: password hashing (Argon2id) and JWT creation/verification.

- Passwords are hashed with Argon2id via passlib. We never store or log plaintext.
- JWTs are signed with the HS256 secret from settings. Access tokens are short-lived;
  refresh tokens are long-lived and carry a token_type claim so they can't be confused.
- Each token carries a unique `jti` so it can be revoked (added to a Redis blacklist on logout).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import jwt
from passlib.context import CryptContext

from app.core.config import settings

# Argon2id is the preferred modern password hash (memory-hard, side-channel resistant).
_pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------
def hash_password(plain_password: str) -> str:
    """Return an Argon2id hash of the given plaintext password."""
    return _pwd_context.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Check a plaintext password against a stored hash. Never raises on mismatch."""
    return _pwd_context.verify(plain_password, password_hash)


# ---------------------------------------------------------------------------
# JWT tokens
# ---------------------------------------------------------------------------
def _create_token(subject: str, token_type: str, expires_delta: timedelta, extra: dict | None = None) -> tuple[str, str]:
    """
    Build a signed JWT.

    Returns (token, jti). The jti (unique token id) lets us revoke a specific token later.
    """
    now = datetime.now(timezone.utc)
    jti = str(uuid.uuid4())
    payload = {
        "sub": subject,          # user id
        "type": token_type,      # "access" or "refresh"
        "jti": jti,
        "iat": now,
        "exp": now + expires_delta,
    }
    if extra:
        payload.update(extra)
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, jti


def create_access_token(user_id: str, roles: list[str] | None = None) -> tuple[str, str]:
    """Short-lived access token. Embeds the user's role names for quick authorization checks."""
    return _create_token(
        subject=user_id,
        token_type="access",
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        extra={"roles": roles or []},
    )


def create_refresh_token(user_id: str) -> tuple[str, str]:
    """Long-lived refresh token (used only to mint new access tokens)."""
    return _create_token(
        subject=user_id,
        token_type="refresh",
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )


def decode_token(token: str) -> dict:
    """
    Decode and verify a JWT. Raises jwt.PyJWTError (or subclass) if invalid/expired.
    Callers should catch and translate to an HTTP 401.
    """
    return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
