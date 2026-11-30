"""
FastAPI dependencies for authentication and authorization.

- get_current_user: decodes the Bearer access token, rejects revoked/expired tokens, loads the
  User from the DB. Use it on any protected route.
- require_roles(*names): returns a dependency that enforces the user holds at least one of the
  named roles. RBAC is checked SERVER-SIDE here — never trust the frontend to hide a button.
"""
from __future__ import annotations

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.redis_client import is_token_blacklisted
from app.core.security import decode_token
from app.db.base import get_db
from app.db.models import User

# Extracts the "Authorization: Bearer <token>" header.
_bearer = HTTPBearer(auto_error=True)

_credentials_error = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    """Resolve and return the authenticated, active user for this request."""
    token = creds.credentials
    try:
        payload = decode_token(token)
    except jwt.PyJWTError:
        raise _credentials_error

    # Only access tokens are valid for API calls (refresh tokens are for /refresh only).
    if payload.get("type") != "access":
        raise _credentials_error

    # Reject revoked tokens (logout adds the jti to the blacklist).
    jti = payload.get("jti")
    if jti and is_token_blacklisted(jti):
        raise _credentials_error

    user_id = payload.get("sub")
    if not user_id:
        raise _credentials_error

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise _credentials_error

    return user


def require_roles(*allowed_role_names: str):
    """
    Build a dependency that allows the request only if the user holds one of the given roles.

    Usage:
        @router.get("/admin/x", dependencies=[Depends(require_roles("Hospital Admin"))])
    """
    def checker(user: User = Depends(get_current_user)) -> User:
        user_role_names = {role.name for role in user.roles}
        if user_role_names.isdisjoint(allowed_role_names):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return user

    return checker
