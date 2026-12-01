"""
Demo-support metadata endpoint.

Exposes the seeded demo accounts so the login screen can offer one-click sign-in during a demo.
Available ONLY when ENVIRONMENT=development, so it can never leak account lists in production.
All these accounts are seeded, synthetic demo users (see docs/README).
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import SessionLocal
from app.db.models import Organization, User
from app.db.seed.seed_all import DEMO_PASSWORD
from pydantic import BaseModel

router = APIRouter(prefix="/api/meta", tags=["meta"])


class DemoAccount(BaseModel):
    domain: str
    organization: str
    username: str
    role: str
    password: str


@router.get("/demo-accounts", response_model=list[DemoAccount])
def demo_accounts() -> list[DemoAccount]:
    """Return seeded demo accounts (development only)."""
    if settings.ENVIRONMENT.lower() != "development":
        raise HTTPException(status_code=404, detail="Not available")

    db: Session = SessionLocal()
    try:
        out: list[DemoAccount] = []
        for user in db.query(User).order_by(User.created_at).all():
            org = db.get(Organization, user.org_id)
            role = user.roles[0].name if user.roles else "(no role)"
            out.append(DemoAccount(
                domain=org.domain_type.value if org else "",
                organization=org.name if org else "",
                username=user.username,
                role=role,
                password=DEMO_PASSWORD,
            ))
        return out
    finally:
        db.close()
