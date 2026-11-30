"""
Authentication endpoints: register, login, refresh, logout, and 'me'.

Flow:
  - register: create a user (password hashed with Argon2id).
  - login: verify credentials, return access + refresh tokens.
  - refresh: exchange a valid refresh token for a new access token.
  - logout: revoke the current access token (adds its jti to the Redis blacklist).
  - me: return the current user's profile.
"""
from __future__ import annotations

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.redis_client import blacklist_token
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.core.dependencies import get_current_user
from app.db.base import get_db
from app.db.models import Organization, Role, User
from app.db.models.enums import EventOutcome
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.services.audit import log_event

router = APIRouter(prefix="/api/auth", tags=["auth"])
_bearer = HTTPBearer(auto_error=True)


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> UserOut:
    """Create a new user under an existing organization."""
    org = db.get(Organization, payload.org_id)
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")

    # Enforce unique username/email.
    existing = db.query(User).filter(
        or_(User.username == payload.username, User.email == payload.email)
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="Username or email already registered")

    user = User(
        org_id=org.id,
        username=payload.username,
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
    )

    # Attach any requested roles that belong to this org.
    if payload.role_names:
        roles = db.query(Role).filter(
            Role.org_id == org.id, Role.name.in_(payload.role_names)
        ).all()
        user.roles.extend(roles)

    db.add(user)
    db.commit()
    db.refresh(user)
    return UserOut.from_model(user)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    """Verify credentials and issue access + refresh tokens."""
    user = db.query(User).filter(
        or_(User.username == payload.username_or_email,
            User.email == payload.username_or_email)
    ).first()

    # Use a constant-ish failure path to avoid leaking which part was wrong.
    if user is None or not verify_password(payload.password, user.password_hash):
        log_event(db, action="login", outcome=EventOutcome.DENIED,
                  user_id=user.id if user else None,
                  ip_address=request.client.host if request.client else None)
        raise HTTPException(status_code=401, detail="Invalid username or password")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    role_names = [r.name for r in user.roles]
    access, _ = create_access_token(user.id, roles=role_names)
    refresh, _ = create_refresh_token(user.id)

    log_event(db, action="login", outcome=EventOutcome.SUCCESS, user_id=user.id,
              ip_address=request.client.host if request.client else None)
    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Exchange a valid refresh token for a fresh access + refresh token pair."""
    try:
        data = decode_token(payload.refresh_token)
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

    if data.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Not a refresh token")

    user = db.get(User, data.get("sub"))
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    role_names = [r.name for r in user.roles]
    access, _ = create_access_token(user.id, roles=role_names)
    new_refresh, _ = create_refresh_token(user.id)
    return TokenResponse(access_token=access, refresh_token=new_refresh)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    creds: HTTPAuthorizationCredentials = Depends(_bearer),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    """Revoke the current access token by blacklisting its jti until it would expire."""
    try:
        data = decode_token(creds.credentials)
        jti = data.get("jti")
        exp = data.get("exp")
        if jti and exp:
            import time
            ttl = max(1, int(exp - time.time()))
            blacklist_token(jti, ttl)
    except jwt.PyJWTError:
        pass  # already invalid; nothing to revoke

    log_event(db, action="logout", outcome=EventOutcome.SUCCESS, user_id=user.id)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    """Return the authenticated user's profile."""
    return UserOut.from_model(user)
