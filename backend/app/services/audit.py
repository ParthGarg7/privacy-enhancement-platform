"""
Audit logging helper.

Writes a SecurityEvent for anything noteworthy (login, logout, record views, exports...).
Rule: NEVER pass raw PII into `detail` — only safe, aggregate metadata
(e.g. "5 shown, 3 masked"). This is the accountability backbone for DPDP alignment.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.models import SecurityEvent
from app.db.models.enums import EventOutcome


def log_event(
    db: Session,
    *,
    action: str,
    outcome: EventOutcome,
    user_id: str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    ip_address: str | None = None,
    detail: str | None = None,
    commit: bool = True,
) -> SecurityEvent:
    """Create (and by default commit) a SecurityEvent row."""
    event = SecurityEvent(
        user_id=user_id,
        action=action,
        outcome=outcome,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_address,
        detail=detail,
    )
    db.add(event)
    if commit:
        db.commit()
    return event
