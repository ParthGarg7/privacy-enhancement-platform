"""
Reusable column mixins.

UUIDMixin  -> string UUID primary key (portable across SQLite/Postgres; no native UUID needed).
TimestampMixin -> created_at timestamp set automatically on insert.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column


def _new_uuid() -> str:
    """Generate a random UUID4 as a 36-char string."""
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    """Timezone-aware UTC now (avoids naive-datetime pitfalls)."""
    return datetime.now(timezone.utc)


class UUIDMixin:
    """Adds a string UUID primary key named `id`."""
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)


class TimestampMixin:
    """Adds a `created_at` column populated on insert."""
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
