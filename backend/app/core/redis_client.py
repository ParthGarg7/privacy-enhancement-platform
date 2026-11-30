"""
Thin Redis helper used for the JWT revocation blacklist (and, later, caching / pub-sub).

Designed to DEGRADE GRACEFULLY: if Redis is not running (common in simple dev), the app still
works — blacklist writes become no-ops and blacklist checks return "not revoked". This keeps
the login flow usable on a machine without Redis, while full revocation works once Redis is up.
"""
from __future__ import annotations

import redis

from app.core.config import settings

# Lazily created singleton client.
_client: redis.Redis | None = None


def get_redis() -> redis.Redis | None:
    """Return a connected Redis client, or None if Redis is unreachable."""
    global _client
    if _client is None:
        try:
            _client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
            _client.ping()  # force a connection check
        except Exception:
            _client = None
    return _client


def blacklist_token(jti: str, ttl_seconds: int) -> None:
    """
    Mark a token's unique id (jti) as revoked for `ttl_seconds` (its remaining lifetime).
    No-op if Redis is unavailable.
    """
    client = get_redis()
    if client is None:
        return
    try:
        client.setex(f"blacklist:{jti}", ttl_seconds, "1")
    except Exception:
        # Never let a cache hiccup break logout.
        pass


def is_token_blacklisted(jti: str) -> bool:
    """Return True if the token id is revoked. Returns False if Redis is unavailable."""
    client = get_redis()
    if client is None:
        return False
    try:
        return client.exists(f"blacklist:{jti}") == 1
    except Exception:
        return False
