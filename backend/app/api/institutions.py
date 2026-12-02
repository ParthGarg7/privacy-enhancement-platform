"""
Public institution endpoints used by the pre-login onboarding flow.

  GET /api/institutions?mode=1|2|3   -> institutions available for a mode (no auth)
  GET /api/institutions/{id}/roles   -> roles a new member may sign up as (admin excluded)

No authentication: these drive the landing page before a user has signed in. They expose only
institution names and non-admin role names, never anything sensitive.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.base import get_db
from app.db.models import Organization, Role

router = APIRouter(prefix="/api/institutions", tags=["institutions"])

# Each mode maps to one domain of institutions.
_MODE_TO_DOMAIN = {
    "1": "hospital", "mode1": "hospital", "hospital": "hospital",
    "2": "university", "mode2": "university", "university": "university",
    "3": "banking", "mode3": "banking", "banking": "banking",
}


def _is_admin_role(name: str) -> bool:
    """Admin roles are provisioned, never self-registered."""
    return "admin" in name.lower()


class InstitutionOut(BaseModel):
    id: str
    name: str
    domain_type: str


@router.get("", response_model=list[InstitutionOut])
def list_institutions(mode: str, db: Session = Depends(get_db)) -> list[InstitutionOut]:
    """List institutions for a mode (mode 1 = hospital, 2 = university, 3 = banking)."""
    domain = _MODE_TO_DOMAIN.get(str(mode).lower())
    if domain is None:
        raise HTTPException(status_code=400, detail="mode must be 1, 2, or 3")
    orgs = db.query(Organization).filter(Organization.domain_type == domain).all()
    return [InstitutionOut(id=o.id, name=o.name, domain_type=o.domain_type.value) for o in orgs]


@router.get("/{org_id}/roles", response_model=list[str])
def institution_roles(org_id: str, db: Session = Depends(get_db)) -> list[str]:
    """Role names a new member may register as (admin roles excluded)."""
    org = db.get(Organization, org_id)
    if org is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    roles = db.query(Role).filter(Role.org_id == org_id).all()
    return [r.name for r in roles if not _is_admin_role(r.name)]
