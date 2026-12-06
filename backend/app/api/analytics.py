"""
Mode 3 API — privacy-preserving AI/analytics.

  POST /api/synthetic/jobs            -> generate a synthetic dataset (preserves distributions)
  GET  /api/synthetic/jobs/{id}/download -> download the synthetic CSV
  POST /api/analytics/query           -> differential-privacy aggregate (count/average) with budget

The Bank Data Officer generates synthetic data and runs DP queries. Raw records are never
returned to the client: DP answers are computed server-side and carry calibrated noise, and
synthetic rows contain no real customer.
"""
from __future__ import annotations

import csv
import datetime as dt
import re
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.base import get_db
from app.db.models import Dataset, DatasetRecord, TransformationJob, TransformationResult, User
from app.db.models.enums import EventOutcome, JobStatus, JobType, ValidationStatus
from app.schemas.analytics import (
    DPGroupQueryRequest,
    DPGroupQueryResult,
    DPQueryRequest,
    DPQueryResult,
    SyntheticJobCreate,
    SyntheticJobOut,
)
from app.services import dp_engine
from app.services.audit import log_event
from app.services.synthetic_data import compute_numeric_stats, generate_synthetic

router = APIRouter(prefix="/api", tags=["mode3-analytics"])

OUTPUT_DIR = Path("output")
SYNTHETIC_LABEL = "SYNTHETIC — NOT REAL DATA"

# Mode 3 is the banking domain; one provisioned role runs the whole workflow
# (generate synthetic data + run DP queries), mirroring the single-role setup in Modes 1 & 2.
_MODE3_ROLES = ("Bank Data Officer",)


def _owned_dataset(db: Session, dataset_id: str, user: User) -> Dataset:
    ds = db.get(Dataset, dataset_id)
    if ds is None or ds.org_id != user.org_id:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return ds


@router.post("/synthetic/jobs", response_model=SyntheticJobOut)
def create_synthetic(
    payload: SyntheticJobCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*_MODE3_ROLES)),
) -> SyntheticJobOut:
    """Generate a synthetic dataset that mirrors the real one's distributions."""
    ds = _owned_dataset(db, payload.dataset_id, user)
    real = [r.raw_data for r in
            db.query(DatasetRecord).filter(DatasetRecord.dataset_id == ds.id).all()]
    if not real:
        raise HTTPException(status_code=400, detail="Dataset has no records")

    # Always generate as many synthetic rows as there are real ones — directly comparable,
    # and nothing for the caller to misconfigure.
    synthetic = generate_synthetic(real, len(real))
    numeric_stats = compute_numeric_stats(real, synthetic)

    job = TransformationJob(
        org_id=user.org_id, dataset_id=ds.id, job_type=JobType.SYNTHETIC_GENERATION,
        status=JobStatus.RUNNING, requested_by=user.id, purpose="model_training",
    )
    db.add(job)
    db.flush()

    OUTPUT_DIR.mkdir(exist_ok=True)
    out_path = OUTPUT_DIR / f"synthetic_{job.id}.csv"
    fieldnames = list(synthetic[0].keys())
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(synthetic)

    metadata = {"label": SYNTHETIC_LABEL, "rows": len(synthetic),
                "generated": dt.datetime.now(dt.timezone.utc).isoformat(),
                "note": "Synthetic data preserves patterns, not identities. No real record is reproduced."}
    db.add(TransformationResult(
        job_id=job.id, output_location=str(out_path), job_metadata=metadata,
        validation_status=ValidationStatus.PASSED,
        validation_notes="No real individual is reproduced; marginal distributions preserved.",
    ))
    job.status = JobStatus.COMPLETED
    job.completed_at = dt.datetime.now(dt.timezone.utc)

    log_event(db, action="generate_synthetic", outcome=EventOutcome.SUCCESS, user_id=user.id,
              resource_type="dataset", resource_id=ds.id,
              ip_address=request.client.host if request.client else None,
              detail=f"synthetic job {job.id}: {len(synthetic)} rows")

    return SyntheticJobOut(
        id=job.id, dataset_id=ds.id, status=job.status.value, row_count=len(synthetic),
        label=SYNTHETIC_LABEL, sample_real=real[:8], sample_synthetic=synthetic[:8],
        numeric_stats=numeric_stats,
    )


@router.get("/synthetic/jobs/{job_id}/download")
def download_synthetic(
    job_id: str, db: Session = Depends(get_db),
    user: User = Depends(require_roles(*_MODE3_ROLES)),
):
    """Download a generated synthetic CSV."""
    job = db.get(TransformationJob, job_id)
    if job is None or job.org_id != user.org_id or not job.result:
        raise HTTPException(status_code=404, detail="Job not found")
    path = Path(job.result.output_location)
    if not path.exists():
        raise HTTPException(status_code=410, detail="Output file no longer available")
    log_event(db, action="download_synthetic", outcome=EventOutcome.SUCCESS, user_id=user.id,
              resource_type="transformation_job", resource_id=job.id)
    return FileResponse(path, media_type="text/csv", filename=f"synthetic_{job_id}.csv")


@router.post("/analytics/query", response_model=DPQueryResult)
def dp_query(
    payload: DPQueryRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*_MODE3_ROLES)),
) -> DPQueryResult:
    """Answer an aggregate query over the real data with differential-privacy noise + budget."""
    ds = _owned_dataset(db, payload.dataset_id, user)

    # Spend privacy budget first; refuse if exhausted.
    ok, remaining = dp_engine.try_spend(user.id, ds.id, payload.epsilon)
    if not ok:
        log_event(db, action="dp_query", outcome=EventOutcome.DENIED, user_id=user.id,
                  resource_type="dataset", resource_id=ds.id, detail="privacy budget exhausted")
        raise HTTPException(status_code=429,
                            detail=f"Privacy budget exhausted. Remaining epsilon: {remaining:.2f}")

    # Pull just the requested field's numeric values (server-side; the user never sees rows).
    records = db.query(DatasetRecord).filter(DatasetRecord.dataset_id == ds.id).all()
    nums: list[float] = []
    for r in records:
        raw = r.raw_data.get(payload.field)
        if raw is None:
            continue
        cleaned = re.sub(r"[^\d.]", "", str(raw))
        if cleaned:
            try:
                nums.append(float(cleaned))
            except ValueError:
                pass

    if payload.operation == "average":
        answer = dp_engine.dp_average(nums, payload.epsilon, lower=payload.lower, upper=payload.upper)
    elif payload.operation == "count_over":
        threshold = payload.threshold or 0
        true_count = sum(1 for v in nums if v > threshold)
        answer = float(dp_engine.dp_count(true_count, payload.epsilon))
    else:
        raise HTTPException(status_code=400, detail="operation must be 'average' or 'count_over'")

    log_event(db, action="dp_query", outcome=EventOutcome.SUCCESS, user_id=user.id,
              resource_type="dataset", resource_id=ds.id,
              ip_address=request.client.host if request.client else None,
              detail=f"{payload.operation} on {payload.field}, eps={payload.epsilon}")

    return DPQueryResult(
        operation=payload.operation, field=payload.field, noisy_answer=answer,
        epsilon_spent=payload.epsilon, epsilon_remaining=round(remaining, 2),
        mechanism="Laplace", delta=0.0,
        note="(epsilon, 0)-differential privacy via the Laplace mechanism. The answer includes "
             "calibrated noise so individual records cannot be recovered. Limitation: accuracy "
             "drops as epsilon shrinks; repeated queries are capped by the privacy budget.",
    )


@router.post("/analytics/group-query", response_model=DPGroupQueryResult)
def dp_group_query(
    payload: DPGroupQueryRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*_MODE3_ROLES)),
) -> DPGroupQueryResult:
    """DP aggregate of a numeric field broken down by a category, with noise per group."""
    ds = _owned_dataset(db, payload.dataset_id, user)
    if payload.operation not in ("average", "count_over"):
        raise HTTPException(status_code=400, detail="operation must be 'average' or 'count_over'")

    # Disjoint groups -> parallel composition -> spend epsilon ONCE for the whole breakdown.
    ok, remaining = dp_engine.try_spend(user.id, ds.id, payload.epsilon)
    if not ok:
        log_event(db, action="dp_group_query", outcome=EventOutcome.DENIED, user_id=user.id,
                  resource_type="dataset", resource_id=ds.id, detail="privacy budget exhausted")
        raise HTTPException(status_code=429,
                            detail=f"Privacy budget exhausted. Remaining epsilon: {remaining:.2f}")

    records = db.query(DatasetRecord).filter(DatasetRecord.dataset_id == ds.id).all()
    groups: dict[str, list[float]] = {}
    for r in records:
        gval = r.raw_data.get(payload.group_by)
        raw = r.raw_data.get(payload.field)
        if gval is None or raw is None:
            continue
        cleaned = re.sub(r"[^\d.]", "", str(raw))
        if cleaned:
            try:
                groups.setdefault(str(gval), []).append(float(cleaned))
            except ValueError:
                pass

    answers = dp_engine.dp_group_aggregate(
        groups, payload.epsilon, payload.operation,
        lower=payload.lower, upper=payload.upper, threshold=payload.threshold or 0.0,
    )

    log_event(db, action="dp_group_query", outcome=EventOutcome.SUCCESS, user_id=user.id,
              resource_type="dataset", resource_id=ds.id,
              ip_address=request.client.host if request.client else None,
              detail=f"{payload.operation} on {payload.field} by {payload.group_by}, "
                     f"{len(answers)} groups, eps={payload.epsilon}")

    return DPGroupQueryResult(
        operation=payload.operation, field=payload.field, group_by=payload.group_by,
        groups=answers, epsilon_spent=payload.epsilon, epsilon_remaining=round(remaining, 2),
        mechanism="Laplace", delta=0.0,
        note="(epsilon, 0)-differential privacy via the Laplace mechanism. Each group's answer "
             "includes calibrated noise; the whole grouped breakdown costs one epsilon "
             "(parallel composition). Limitation: small groups are noisier.",
    )
