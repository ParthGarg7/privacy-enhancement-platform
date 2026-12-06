"""
Admin access-control API (Mode 1).

Lets an organization admin (e.g. "Hospital Admin") see and edit the per-role, per-field access
matrix for their organization's records — i.e. decide, for every role, which fields are shown,
masked, restricted or hidden. Edits write RoleFieldPermission rows (the explicit overrides that
take priority over the risk-ceiling fallback), and every change is audited.

  GET /api/admin/field-matrix   -> the full role x field matrix (effective action + whether it
                                   is an explicit override or inherited from the risk ceiling)
  PUT /api/admin/field-matrix   -> apply a list of (role, field, action) changes; action
                                   "inherit" clears the explicit override for that cell
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.base import get_db
from app.db.models import (
    Dataset,
    DatasetRecord,
    Role,
    RoleFieldPermission,
    RolePolicy,
    User,
)
from app.db.models.enums import EventOutcome, FieldAction
from app.services.audit import log_event
from app.services.pii_detection import detect_in_record
from app.services.policy_engine import decide_field, resolve_ceiling
from app.services.risk_engine import assess_record, load_active_rules

router = APIRouter(prefix="/api/admin", tags=["admin"])

# Decision (allow/mask/restrict/deny) -> the FieldAction wording used in the editor.
_DECISION_TO_ACTION = {"allow": "show", "mask": "mask", "restrict": "restrict", "deny": "deny"}
_VALID_ACTIONS = {"show", "mask", "restrict", "deny"}  # plus "inherit" to clear an override


def require_org_admin(user: User = Depends(get_current_user)) -> User:
    """Allow only a user holding an admin role (role name contains 'admin') in their org."""
    if not any("admin" in r.name.lower() for r in user.roles):
        raise HTTPException(status_code=403, detail="Admin role required.")
    return user


# ---- Schemas ----
class FieldInfo(BaseModel):
    name: str
    risk_level: str


class Cell(BaseModel):
    action: str        # show | mask | restrict | deny
    explicit: bool     # True = admin override, False = inherited from the risk ceiling


class MatrixOut(BaseModel):
    dataset_type: str
    organization: str
    fields: list[FieldInfo]
    roles: list[str]
    actions: list[str]                       # selectable actions for the UI
    matrix: dict[str, dict[str, Cell]]       # role_name -> field_name -> cell


class MatrixUpdate(BaseModel):
    role_name: str
    field_name: str
    action: str        # show | mask | restrict | deny | inherit


class MatrixUpdateIn(BaseModel):
    updates: list[MatrixUpdate]


def _org_dataset(db: Session, user: User) -> Dataset:
    ds = db.query(Dataset).filter(Dataset.org_id == user.org_id).first()
    if ds is None:
        raise HTTPException(status_code=404, detail="No dataset for this organization")
    return ds


def _field_risk(db: Session, user: User, ds: Dataset) -> tuple[list[str], dict]:
    """Field order + risk level per field, derived the same way the record view does."""
    record = db.query(DatasetRecord).filter(DatasetRecord.dataset_id == ds.id).first()
    if record is None:
        return [], {}
    raw = record.raw_data
    detections = detect_in_record(raw)
    rules = load_active_rules(db, user.organization.domain_type.value, org_id=user.org_id)
    risk = assess_record(raw, detections, rules)
    risk_by_field = {f: fr.risk_level for f, fr in risk.items()}
    return list(raw.keys()), risk_by_field


def _build_matrix(db: Session, user: User) -> MatrixOut:
    ds = _org_dataset(db, user)
    fields, risk_by_field = _field_risk(db, user, ds)
    roles = db.query(Role).filter(Role.org_id == user.org_id).order_by(Role.name).all()

    matrix: dict[str, dict[str, Cell]] = {}
    for role in roles:
        explicit_rows = db.query(RoleFieldPermission).filter(
            RoleFieldPermission.role_id == role.id,
            RoleFieldPermission.dataset_type == ds.dataset_type,
            RoleFieldPermission.purpose_scope.is_(None),
        ).all()
        explicit = {r.field_name: r.action for r in explicit_rows}
        ceiling = resolve_ceiling(
            [p.max_risk_level for p in db.query(RolePolicy).filter(RolePolicy.role_id == role.id)]
        )

        row: dict[str, Cell] = {}
        for field in fields:
            if field in explicit:
                row[field] = Cell(action=explicit[field].value, explicit=True)
            else:
                dec = decide_field(field, risk_by_field.get(field), None, ceiling)
                row[field] = Cell(action=_DECISION_TO_ACTION[dec.decision.value], explicit=False)
        matrix[role.name] = row

    return MatrixOut(
        dataset_type=ds.dataset_type,
        organization=user.organization.name,
        fields=[FieldInfo(name=f, risk_level=risk_by_field.get(f).value if risk_by_field.get(f) else "low")
                for f in fields],
        roles=[r.name for r in roles],
        actions=["show", "mask", "restrict", "deny"],
        matrix=matrix,
    )


@router.get("/field-matrix", response_model=MatrixOut)
def get_field_matrix(
    db: Session = Depends(get_db),
    user: User = Depends(require_org_admin),
) -> MatrixOut:
    """Return the full role x field access matrix for the admin's organization."""
    return _build_matrix(db, user)


@router.put("/field-matrix", response_model=MatrixOut)
def update_field_matrix(
    payload: MatrixUpdateIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_org_admin),
) -> MatrixOut:
    """Apply (role, field, action) changes. action='inherit' clears the explicit override."""
    ds = _org_dataset(db, user)
    roles_by_name = {r.name: r for r in db.query(Role).filter(Role.org_id == user.org_id).all()}

    for u in payload.updates:
        role = roles_by_name.get(u.role_name)
        if role is None:
            raise HTTPException(status_code=404, detail=f"Unknown role: {u.role_name}")
        if u.action != "inherit" and u.action not in _VALID_ACTIONS:
            raise HTTPException(status_code=400, detail=f"Invalid action: {u.action}")

        existing = db.query(RoleFieldPermission).filter(
            RoleFieldPermission.role_id == role.id,
            RoleFieldPermission.dataset_type == ds.dataset_type,
            RoleFieldPermission.field_name == u.field_name,
            RoleFieldPermission.purpose_scope.is_(None),
        ).first()

        if u.action == "inherit":
            if existing is not None:
                db.delete(existing)
        elif existing is not None:
            existing.action = FieldAction(u.action)
        else:
            db.add(RoleFieldPermission(
                role_id=role.id, dataset_type=ds.dataset_type,
                field_name=u.field_name, action=FieldAction(u.action), purpose_scope=None,
            ))

        log_event(
            db, action="update_field_permission", outcome=EventOutcome.SUCCESS, user_id=user.id,
            resource_type="role_field_permission", resource_id=role.id,
            ip_address=request.client.host if request.client else None,
            detail=f"{role.name}.{u.field_name} -> {u.action}",
        )

    db.commit()
    return _build_matrix(db, user)
