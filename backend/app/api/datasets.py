"""
Dataset & record endpoints, including the Mode 1 protected record view.

  GET /api/datasets                      -> datasets in the caller's organization
  GET /api/datasets/{id}/records         -> record ids + neutral labels (no sensitive values)
  GET /api/records/{id}?purpose=...      -> the role-aware, masked view of one record

Authorization: a user may only touch datasets/records in their own organization. The record
view additionally applies per-field RBAC via the policy engine.
"""
from __future__ import annotations

import datetime as dt
import random
import string

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.db.base import get_db
from app.db.models import Dataset, DatasetRecord, User
from app.db.models.enums import EventOutcome
from app.schemas.records import DatasetOut, PatientIntakeCreate, RecordSummary, RecordViewOut
from app.services.audit import log_event
from app.services.record_view import build_record_view, default_purpose_for_user

# Front-desk registration (Mode 1) is a Receptionist task; Hospital Admin can also do it.
_INTAKE_ROLES = ("Receptionist", "Hospital Admin")

router = APIRouter(prefix="/api", tags=["records"])


def _is_patient(user: User) -> bool:
    """A self-service login scoped to exactly one record (see User.linked_record_id)."""
    return any(r.name == "Patient" for r in user.roles)


@router.get("/datasets", response_model=list[DatasetOut])
def list_datasets(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[DatasetOut]:
    """List datasets belonging to the caller's organization."""
    rows = db.query(Dataset).filter(Dataset.org_id == user.org_id).all()
    out = []
    for ds in rows:
        count = db.query(func.count(DatasetRecord.id)).filter(
            DatasetRecord.dataset_id == ds.id
        ).scalar()
        out.append(DatasetOut(id=ds.id, name=ds.name, dataset_type=ds.dataset_type,
                              record_count=count or 0))
    return out


@router.get("/datasets/{dataset_id}/records", response_model=list[RecordSummary])
def list_records(
    dataset_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[RecordSummary]:
    """List records in a dataset as neutral labels (Record 1..N) — no sensitive values leaked.

    A Patient login is self-service and record-scoped: it sees its own linked record only
    (labelled "My record"), never the rest of the dataset, regardless of dataset_id.
    """
    dataset = db.get(Dataset, dataset_id)
    if dataset is None or dataset.org_id != user.org_id:
        raise HTTPException(status_code=404, detail="Dataset not found")

    if _is_patient(user):
        if user.linked_record_id is None:
            return []
        record = db.get(DatasetRecord, user.linked_record_id)
        if record is None or record.dataset_id != dataset_id:
            return []
        return [RecordSummary(id=record.id, label="My record")]

    records = db.query(DatasetRecord).filter(
        DatasetRecord.dataset_id == dataset_id
    ).order_by(DatasetRecord.created_at).all()
    return [RecordSummary(id=r.id, label=f"{dataset.dataset_type} #{i + 1}")
            for i, r in enumerate(records)]


@router.post("/datasets/{dataset_id}/records", response_model=RecordSummary, status_code=201)
def create_patient_record(
    dataset_id: str,
    payload: PatientIntakeCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*_INTAKE_ROLES)),
) -> RecordSummary:
    """Register a new patient at the front desk (Mode 1).

    Writes directly to the dataset_records table, so the new patient persists in the
    database like every other record — it survives app restarts and is only gone if the
    demo seed script is re-run (which replaces all demo data).
    """
    dataset = db.get(Dataset, dataset_id)
    if dataset is None or dataset.org_id != user.org_id or dataset.dataset_type != "patient_record":
        raise HTTPException(status_code=404, detail="Dataset not found")

    patient_id = "PAT-" + "".join(random.choices(string.digits, k=8))
    raw_data = {
        "patient_id": patient_id,
        "full_name": payload.full_name.strip(),
        "date_of_birth": payload.date_of_birth,
        "gender": payload.gender,
        "phone": payload.phone,
        "email": payload.email,
        "aadhaar_number": payload.aadhaar_number,
        # Clinical/billing fields are outside the Receptionist's view permissions — they're
        # filled in later by the relevant staff, not collected at front-desk registration.
        "blood_group": "Not yet recorded",
        "allergies": "Not yet recorded",
        "diagnosis": "Pending clinical assessment",
        "prescribed_medication": "Not yet prescribed",
        "treating_doctor": "Not yet assigned",
        "room_ward": payload.room_ward,
        "admission_date": payload.admission_date or dt.date.today().isoformat(),
        "insurance_provider": "Not yet recorded",
        "insurance_policy_no": "Not yet recorded",
        "billing_amount": "₹0",
        "emergency_contact": payload.emergency_contact,
    }
    record = DatasetRecord(dataset_id=dataset.id, raw_data=raw_data)
    db.add(record)
    db.commit()
    db.refresh(record)

    log_event(db, action="create_patient_record", outcome=EventOutcome.SUCCESS, user_id=user.id,
              resource_type="dataset_record", resource_id=record.id,
              ip_address=request.client.host if request.client else None,
              detail=f"registered new patient {patient_id}")

    count = db.query(func.count(DatasetRecord.id)).filter(
        DatasetRecord.dataset_id == dataset.id
    ).scalar()
    return RecordSummary(id=record.id, label=f"{dataset.dataset_type} #{count}")


@router.get("/records/{record_id}", response_model=RecordViewOut)
def view_record(
    record_id: str,
    request: Request,
    purpose: str | None = Query(default=None, description="Access purpose; defaults to the role's purpose"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RecordViewOut:
    """Return the role-aware, privacy-protected view of a single record (Mode 1)."""
    record = db.get(DatasetRecord, record_id)
    if record is None or record.dataset.org_id != user.org_id:
        raise HTTPException(status_code=404, detail="Record not found")
    # A Patient login may only ever view its own linked record — never anyone else's, even
    # by guessing another record's id.
    if _is_patient(user) and record.id != user.linked_record_id:
        raise HTTPException(status_code=404, detail="Record not found")

    # Resolve the purpose (explicit query param, else the user's default role purpose).
    resolved_purpose = purpose or default_purpose_for_user(db, user)
    if not resolved_purpose:
        raise HTTPException(status_code=400, detail="No purpose available for this user's roles")

    view = build_record_view(
        db, user, record, resolved_purpose,
        ip_address=request.client.host if request.client else None,
    )

    # Convert the dataclass view into the response schema.
    return RecordViewOut(
        record_id=view.record_id,
        dataset_type=view.dataset_type,
        domain_type=view.domain_type,
        purpose=view.purpose,
        viewer_roles=view.viewer_roles,
        fields=[f.__dict__ for f in view.fields],
        summary=view.summary,
    )
