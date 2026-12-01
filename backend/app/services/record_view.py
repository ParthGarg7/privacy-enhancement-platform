"""
Mode 1 orchestration: build the role-aware, privacy-protected view of a single record.

Pipeline (the heart of the platform):
    detect PII -> classify risk -> policy decision (role + purpose) -> mask/restrict -> audit

This service is deliberately thin glue over the already-tested engines so the API layer stays
small. It returns a structured view plus a summary ("5 shown, 3 masked, 4 restricted").
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.db.models import (
    DatasetRecord,
    RoleFieldPermission,
    RolePolicy,
    User,
)
from app.db.models.enums import EventOutcome, FieldAction, PolicyDecisionEnum, RiskLevel
from app.services import transformation
from app.services.audit import log_event
from app.services.pii_detection import detect_in_record
from app.services.policy_engine import (
    decide_record,
    merge_explicit_permissions,
    resolve_ceiling,
)
from app.services.risk_engine import assess_record, load_active_rules


@dataclass
class RenderedField:
    field_name: str
    display_value: str
    decision: str          # allow | mask | restrict | deny
    risk_level: str        # low | medium | high | restricted
    reason: str


@dataclass
class RecordView:
    record_id: str
    dataset_type: str
    domain_type: str
    purpose: str
    viewer_roles: list[str]
    fields: list[RenderedField]
    summary: dict[str, int]  # counts per decision


def _explicit_perms_for_user(db: Session, user: User, dataset_type: str, purpose: str) -> dict[str, FieldAction]:
    """Merge this user's explicit field permissions across all their roles (most permissive)."""
    per_role: list[dict[str, FieldAction]] = []
    for role in user.roles:
        rows = db.query(RoleFieldPermission).filter(
            RoleFieldPermission.role_id == role.id,
            RoleFieldPermission.dataset_type == dataset_type,
        ).all()
        # Honour purpose_scope: a null scope applies to any purpose.
        role_map = {
            r.field_name: r.action
            for r in rows
            if r.purpose_scope is None or r.purpose_scope == purpose
        }
        if role_map:
            per_role.append(role_map)
    return merge_explicit_permissions(per_role)


def _ceiling_for_user(db: Session, user: User, purpose: str) -> RiskLevel | None:
    """Highest risk ceiling among the user's roles for this purpose (fallback when no explicit perm)."""
    ceilings: list[RiskLevel] = []
    for role in user.roles:
        for pol in db.query(RolePolicy).filter(
            RolePolicy.role_id == role.id, RolePolicy.purpose == purpose
        ):
            ceilings.append(pol.max_risk_level)
    return resolve_ceiling(ceilings)


def default_purpose_for_user(db: Session, user: User) -> str | None:
    """Pick a sensible default purpose: the purpose of the user's first role policy."""
    for role in user.roles:
        pol = db.query(RolePolicy).filter(RolePolicy.role_id == role.id).first()
        if pol:
            return pol.purpose
    return None


def build_record_view(
    db: Session,
    user: User,
    record: DatasetRecord,
    purpose: str,
    ip_address: str | None = None,
) -> RecordView:
    """Run the full Mode 1 pipeline for one record and log the access."""
    domain_type = user.organization.domain_type.value
    dataset_type = record.dataset.dataset_type
    raw = record.raw_data

    # 1-2. Detect PII and classify risk using this domain's configurable rules.
    detections = detect_in_record(raw)
    rules = load_active_rules(db, domain_type, org_id=user.org_id)
    risk = assess_record(raw, detections, rules)
    risk_by_field = {f: fr.risk_level for f, fr in risk.items()}

    # Group detected entity types per field (for masking hints).
    entities_by_field: dict[str, set[str]] = {}
    for d in detections:
        entities_by_field.setdefault(d.field_name, set()).add(d.entity_type)

    # 3. Policy decisions (explicit permissions override the risk-ceiling fallback).
    explicit = _explicit_perms_for_user(db, user, dataset_type, purpose)
    ceiling = _ceiling_for_user(db, user, purpose)
    decisions = decide_record(list(raw.keys()), risk_by_field, explicit, ceiling)

    # 4. Render each field (mask/restrict) and tally a summary.
    fields: list[RenderedField] = []
    summary = {"allow": 0, "mask": 0, "restrict": 0, "deny": 0}
    for d in decisions:
        display = transformation.render_value(
            d.field_name, raw.get(d.field_name), d.decision, entities_by_field.get(d.field_name)
        )
        summary[d.decision.value] += 1
        fields.append(RenderedField(
            field_name=d.field_name,
            display_value=display,
            decision=d.decision.value,
            risk_level=d.risk_level.value,
            reason=d.reason,
        ))

    # 5. Audit — metadata only, never raw PII.
    log_event(
        db,
        action="view_record",
        outcome=EventOutcome.SUCCESS,
        user_id=user.id,
        resource_type="dataset_record",
        resource_id=record.id,
        ip_address=ip_address,
        detail=(f"{summary['allow']} shown, {summary['mask']} masked, "
                f"{summary['restrict']} restricted, {summary['deny']} denied; purpose={purpose}"),
    )

    return RecordView(
        record_id=record.id,
        dataset_type=dataset_type,
        domain_type=domain_type,
        purpose=purpose,
        viewer_roles=[r.name for r in user.roles],
        fields=fields,
        summary=summary,
    )
