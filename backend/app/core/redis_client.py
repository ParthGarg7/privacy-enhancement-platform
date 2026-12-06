"""
Thin Redis helper used for the JWT revocation blacklist (and the Mode 3 privacy-budget cache).

Designed to DEGRADE GRACEFULLY: if Redis is not running (common in simple dev — and this repo
deliberately does not require it), the app still works: blacklist writes become no-ops, blacklist
checks return "not revoked", and the DP budget falls back to an in-process counter. This keeps
every flow usable on a machine without Redis.

IMPORTANT (perf): `is_token_blacklisted` runs on EVERY authenticated request (it's inside
`get_current_user`, which every protected endpoint in every mode depends on). So if Redis is
down, we must fail FAST and only once in a while — never attempt + block on a fresh TCP connect
on every single request. Two guards make that true:
  1. An explicit short connect/read timeout, so even a worst-case hang (e.g. a VPN or firewall
     silently dropping the packet instead of refusing the connection) costs a few hundred ms,
     not several seconds.
  2. A cooldown: once a connection attempt fails, we stop retrying for RETRY_COOLDOWN_SECONDS
     and just return None immediately. Every other request in that window costs ~0ms.
"""
from __future__ import annotations

import time

import redis

from app.core.config import settings

# How long to wait for Redis before giving up on one attempt.
_CONNECT_TIMEOUT_SECONDS = 0.3

# After a failed connection attempt, don't try again for this long — just return None.
RETRY_COOLDOWN_SECONDS = 15.0

# Lazily created singleton client, and when we last failed to connect (monotonic seconds).
_client: redis.Redis | None = None
_last_failure: float | None = None


def get_redis() -> redis.Redis | None:
    """
    Return a connected Redis client, or None if Redis is unreachable.

    Fails fast: a short timeout bounds the worst case, and a cooldown after a failure means we
    don't re-attempt the connection on every call while Redis stays down.
    """
    global _client, _last_failure
    if _client is not None:
        return _client

    if _last_failure is not None and (time.monotonic() - _last_failure) < RETRY_COOLDOWN_SECONDS:
        return None  # still in cooldown — don't even try

    try:
        client = redis.Redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=_CONNECT_TIMEOUT_SECONDS,
            socket_timeout=_CONNECT_TIMEOUT_SECONDS,
        )
        client.ping()  # force a connection check
        _client = client
        _last_failure = None
        return _client
    except Exception:
        _client = None
        _last_failure = time.monotonic()
        return None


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
        # A write failure after a successful ping means Redis dropped mid-request; treat it like
        # unavailable so the next call re-checks rather than trusting a stale client.
        _reset_after_runtime_failure()


def is_token_blacklisted(jti: str) -> bool:
    """Return True if the token id is revoked. Returns False if Redis is unavailable."""
    client = get_redis()
    if client is None:
        return False
    try:
        return client.exists(f"blacklist:{jti}") == 1
    except Exception:
        _reset_after_runtime_failure()
        return False


def _reset_after_runtime_failure() -> None:
    """A previously-good client just failed mid-call (e.g. Redis was stopped). Drop it and start
    the cooldown, so we don't keep handing out a dead client or hammering a dead connection."""
    global _client, _last_failure
    _client = None
    _last_failure = time.monotonic()
