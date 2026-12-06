"""
Mode 2 API — privacy-preserving data sharing.

  POST /api/sharing/preview        -> detect PII + suggest a per-field transformation plan
  POST /api/sharing/jobs           -> run a release: transform all records, validate, store CSV
  GET  /api/sharing/jobs           -> list this org's release jobs
  GET  /api/sharing/jobs/{id}      -> one job's detail
  GET  /api/sharing/jobs/{id}/download -> download the transformed release CSV
  POST /api/sharing/jobs/{id}/email    -> email the transformed release CSV to an address

Data-preparation roles create releases; any same-org user may download an approved release
(the External Recruiter only ever sees the transformed output, never the original dataset).
"""
from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.db.base import get_db
from app.db.models import (
    Dataset,
    DatasetRecord,
    TransformationJob,
    TransformationResult,
    User,
)
from app.db.models.enums import EventOutcome, JobStatus, JobType, ValidationStatus
from app.schemas.sharing import (
    ScenarioOut,
    ShareEmailRequest,
    SharePreviewField,
    SharePreviewOut,
    ShareJobCreate,
    ShareJobOut,
)
from app.services import sharing, sharing_scenarios
from app.services.audit import log_event
from app.services.email import EmailNotConfigured, send_email
from app.services.pii_detection import detect_in_record
from app.services.risk_engine import assess_record, load_active_rules

router = APIRouter(prefix="/api/sharing", tags=["mode2-sharing"])

# Release CSVs are written here (git-ignored). Created on first use.
OUTPUT_DIR = Path("output")

# Roles permitted to prepare/transform data for sharing (one per domain that uses Mode 2).
_PREP_ROLES = ("Registrar", "Bank Data Officer", "Hospital Admin")


def _get_owned_dataset(db: Session, dataset_id: str, user: User) -> Dataset:
    ds = db.get(Dataset, dataset_id)
    if ds is None or ds.org_id != user.org_id:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return ds


@router.get("/scenarios", response_model=list[ScenarioOut])
def list_scenarios(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*_PREP_ROLES)),
) -> list[ScenarioOut]:
    """List the sharing scenarios available for this org's dataset type."""
    ds = db.query(Dataset).filter(Dataset.org_id == user.org_id).first()
    if ds is None:
        return []
    return [ScenarioOut(**s) for s in sharing_scenarios.list_scenarios(ds.dataset_type)]


@router.post("/preview", response_model=SharePreviewOut)
def preview(
    body: dict,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*_PREP_ROLES)),
) -> SharePreviewOut:
    """
    Detect PII on a sample record and propose a per-field plan.

    If a scenario_id is supplied, the scenario's default plan drives the suggested actions;
    otherwise the risk-based auto-suggestion is used. The admin can still override any field.
    """
    dataset_id = body.get("dataset_id")
    scenario_id = body.get("scenario_id")
    ds = _get_owned_dataset(db, dataset_id, user)

    records = db.query(DatasetRecord).filter(DatasetRecord.dataset_id == ds.id).all()
    if not records:
        raise HTTPException(status_code=400, detail="Dataset has no records")

    sample = records[0].raw_data
    detections = detect_in_record(sample)
    rules = load_active_rules(db, user.organization.domain_type.value, org_id=user.org_id)
    risk = assess_record(sample, detections, rules)

    # Scenario plan takes priority; fall back to the risk-based auto-suggestion per field.
    auto_plan = sharing.suggest_field_plan(sample, detections, risk)
    scenario_plan = sharing_scenarios.plan_for(ds.dataset_type, scenario_id) if scenario_id else {}

    def action_for(field: str) -> str:
        if field in scenario_plan:
            return scenario_plan[field]["action"]
        return auto_plan.get(field, {"action": "keep"})["action"]

    entities_by_field: dict[str, set[str]] = {}
    for d in detections:
        entities_by_field.setdefault(d.field_name, set()).add(d.entity_type)

    fields = [
        SharePreviewField(
            field_name=fname,
            risk_level=(risk[fname].risk_level.value if fname in risk else "low"),
            entity_types=sorted(entities_by_field.get(fname, set())),
            suggested_action=action_for(fname),
            sample_value=str(sample.get(fname, "")),
        )
        for fname in sample.keys()
    ]
    return SharePreviewOut(
        dataset_id=ds.id, dataset_type=ds.dataset_type,
        record_count=len(records), fields=fields,
    )


@router.get("/records")
def list_raw_records(
    dataset_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*_PREP_ROLES)),
) -> dict:
    """Return ALL raw records for the dataset (the data owner is authorised to see them).

    Drives the left-hand 'original data' panel of the Mode 2 workspace.
    """
    ds = _get_owned_dataset(db, dataset_id, user)
    recs = db.query(DatasetRecord).filter(
        DatasetRecord.dataset_id == ds.id
    ).order_by(DatasetRecord.created_at).all()
    rows = [r.raw_data for r in recs]
    fields = list(rows[0].keys()) if rows else []
    return {"dataset_id": ds.id, "fields": fields, "rows": rows}


@router.post("/jobs", response_model=ShareJobOut)
def create_job(
    payload: ShareJobCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*_PREP_ROLES)),
) -> ShareJobOut:
    """Transform all records per the field plan, validate, and store the release CSV."""
    ds = _get_owned_dataset(db, payload.dataset_id, user)
    # Order by created_at so the pseudonym numbering matches the live client-side preview.
    records = [r.raw_data for r in
               db.query(DatasetRecord).filter(DatasetRecord.dataset_id == ds.id)
               .order_by(DatasetRecord.created_at).all()]
    if not records:
        raise HTTPException(status_code=400, detail="Dataset has no records")

    # Create the job row (running).
    job = TransformationJob(
        org_id=user.org_id, dataset_id=ds.id, job_type=JobType.PSEUDONYMISATION,
        status=JobStatus.RUNNING, requested_by=user.id, purpose=payload.purpose,
    )
    db.add(job)
    db.flush()

    # Transform + validate.
    plan = {k: v.model_dump(exclude_none=True) for k, v in payload.field_plan.items()}
    out_rows = sharing.build_release(records, plan, salt=job.id)
    v_status, v_notes = sharing.validate_release(out_rows)

    # Write CSV output.
    OUTPUT_DIR.mkdir(exist_ok=True)
    out_path = OUTPUT_DIR / f"release_{job.id}.csv"
    fieldnames: list[str] = []
    for row in out_rows:
        for k in row:
            if k not in fieldnames:
                fieldnames.append(k)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(out_rows)

    metadata = {
        "transformations": sorted({spec.get("action") for spec in plan.values()}),
        "retention_days": 30,
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(),
        "note": "Pseudonymisation does not guarantee anonymisation.",
    }

    # Persist result + finish job.
    result = TransformationResult(
        job_id=job.id, output_location=str(out_path), job_metadata=metadata,
        validation_status=ValidationStatus(v_status), validation_notes=v_notes,
    )
    job.status = JobStatus.COMPLETED
    job.completed_at = dt.datetime.now(dt.timezone.utc)
    db.add(result)

    log_event(db, action="create_release", outcome=EventOutcome.SUCCESS, user_id=user.id,
              resource_type="dataset", resource_id=ds.id,
              ip_address=request.client.host if request.client else None,
              detail=f"release job {job.id}: {len(out_rows)} rows, validation={v_status}")

    return ShareJobOut(
        id=job.id, dataset_id=ds.id, status=job.status.value, purpose=job.purpose,
        validation_status=v_status, validation_notes=v_notes, record_count=len(out_rows),
        metadata=metadata,
        sample_before=records[0],
        sample_after=out_rows[0] if out_rows else {},
    )


@router.get("/jobs", response_model=list[ShareJobOut])
def list_jobs(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[ShareJobOut]:
    """List release jobs for the caller's organization."""
    jobs = db.query(TransformationJob).filter(
        TransformationJob.org_id == user.org_id,
        TransformationJob.job_type == JobType.PSEUDONYMISATION,
    ).order_by(TransformationJob.created_at.desc()).all()
    out = []
    for job in jobs:
        res = job.result
        out.append(ShareJobOut(
            id=job.id, dataset_id=job.dataset_id, status=job.status.value, purpose=job.purpose,
            validation_status=res.validation_status.value if res else "unknown",
            validation_notes=res.validation_notes if res else "",
            record_count=(res.job_metadata or {}).get("record_count", 0) if res else 0,
            metadata=res.job_metadata if res else {},
            sample_before={}, sample_after={},
        ))
    return out


@router.get("/jobs/{job_id}/download")
def download(job_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Download a completed release CSV (same-org only). External recipients use this endpoint."""
    job = db.get(TransformationJob, job_id)
    if job is None or job.org_id != user.org_id:
        raise HTTPException(status_code=404, detail="Job not found")
    if not job.result or not job.result.output_location:
        raise HTTPException(status_code=400, detail="No output available")
    path = Path(job.result.output_location)
    if not path.exists():
        raise HTTPException(status_code=410, detail="Output file no longer available")
    log_event(db, action="download_release", outcome=EventOutcome.SUCCESS, user_id=user.id,
              resource_type="transformation_job", resource_id=job.id)
    return FileResponse(path, media_type="text/csv", filename=f"release_{job_id}.csv")


@router.post("/jobs/{job_id}/email")
def email_release(
    job_id: str,
    payload: ShareEmailRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*_PREP_ROLES)),
) -> dict:
    """Email a completed release CSV directly to an address (same-org job only).

    Only the data-preparation roles may do this (same gate as creating the release) — emailing
    a release is itself a disclosure, so it is audit-logged exactly like a download.
    """
    job = db.get(TransformationJob, job_id)
    if job is None or job.org_id != user.org_id:
        raise HTTPException(status_code=404, detail="Job not found")
    if not job.result or not job.result.output_location:
        raise HTTPException(status_code=400, detail="No output available")
    path = Path(job.result.output_location)
    if not path.exists():
        raise HTTPException(status_code=410, detail="Output file no longer available")

    filename = f"release_{job_id}.csv"
    subject = f"[{user.organization.name}] Privacy-preserving data release ({job.purpose})"
    body = (
        f"Attached is the transformed, privacy-preserving release '{filename}'.\n\n"
        f"Purpose: {job.purpose}\n"
        f"Records: {(job.result.job_metadata or {}).get('record_count', 'n/a')}\n"
        f"Validation: {job.result.validation_status.value}\n\n"
        "This file has already been pseudonymised / masked per the organization's sharing "
        "policy. Pseudonymisation does not guarantee anonymisation — re-identification may "
        "still be possible by combining this data with other sources, so handle it accordingly.\n\n"
        f"Sent by {user.full_name} via the AI Privacy Enhancement Platform."
    )

    try:
        send_email(payload.recipient_email, subject, body, attachment_path=path, attachment_filename=filename)
    except EmailNotConfigured as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except OSError as e:
        log_event(db, action="email_release", outcome=EventOutcome.ERROR, user_id=user.id,
                  resource_type="transformation_job", resource_id=job.id,
                  ip_address=request.client.host if request.client else None,
                  detail=f"email to {payload.recipient_email} failed: {e}")
        raise HTTPException(status_code=502, detail=f"Could not send email: {e}") from e

    log_event(db, action="email_release", outcome=EventOutcome.SUCCESS, user_id=user.id,
              resource_type="transformation_job", resource_id=job.id,
              ip_address=request.client.host if request.client else None,
              detail=f"release job {job.id} emailed to {payload.recipient_email}")
    return {"sent": True, "recipient_email": payload.recipient_email}
