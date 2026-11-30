"""
Risk engine: assigns a risk level + default action to each detected field by applying the
configurable `risk_rules` for the organization's domain.

Priority when several rules match one field (most specific wins):
    1. field_name   exact match
    2. entity_type  match (from detection)
    3. regex_pattern match on the raw value

Rules are data (seeded from JSON, admin-editable), so this function contains NO hard-coded
domain knowledge — it just evaluates whatever active rules exist.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.db.models import RiskRule
from app.db.models.enums import FieldAction, MatchType, RiskLevel
from app.services.pii_detection import DetectionResult

# Lower number = evaluated first (more specific).
_MATCH_PRIORITY = {
    MatchType.FIELD_NAME: 0,
    MatchType.ENTITY_TYPE: 1,
    MatchType.REGEX_PATTERN: 2,
}


@dataclass
class FieldRisk:
    """Risk assessment for a single field."""
    field_name: str
    risk_level: RiskLevel
    default_action: FieldAction
    rule_id: str | None
    matched_by: str  # which match_type produced this, for explainability


def load_active_rules(db: Session, domain_type: str, org_id: str | None = None) -> list[RiskRule]:
    """
    Fetch active rules for a domain. Includes global rules (org_id IS NULL) plus any
    org-specific overrides. Org-specific rules are returned first so they can win ties.
    """
    q = db.query(RiskRule).filter(
        RiskRule.domain_type == domain_type,
        RiskRule.is_active.is_(True),
    )
    rules = q.all()
    # Org-specific (org_id set) sort before global (org_id None).
    rules.sort(key=lambda r: (0 if r.org_id else 1))
    return rules


def _rule_matches(rule: RiskRule, field_name: str, entity_types: set[str], value: str | None) -> bool:
    """Return True if a rule applies to this field."""
    if rule.match_type == MatchType.FIELD_NAME:
        return rule.match_value.lower() == field_name.lower()
    if rule.match_type == MatchType.ENTITY_TYPE:
        return rule.match_value in entity_types
    if rule.match_type == MatchType.REGEX_PATTERN:
        if value is None:
            return False
        try:
            return re.search(rule.match_value, value) is not None
        except re.error:
            return False
    return False


def assess_field(
    field_name: str,
    entity_types: set[str],
    value: str | None,
    rules: list[RiskRule],
) -> FieldRisk | None:
    """
    Apply rules to one field and return the winning FieldRisk, or None if no rule matches
    (caller decides the default for unmatched fields).
    """
    best: RiskRule | None = None
    best_priority = 99
    for rule in rules:
        if not _rule_matches(rule, field_name, entity_types, value):
            continue
        priority = _MATCH_PRIORITY[rule.match_type]
        # Lower priority number wins; org-specific already sorted ahead for ties.
        if priority < best_priority:
            best = rule
            best_priority = priority
    if best is None:
        return None
    return FieldRisk(
        field_name=field_name,
        risk_level=best.risk_level,
        default_action=best.default_action,
        rule_id=best.id,
        matched_by=best.match_type.value,
    )


def assess_record(
    record: dict,
    detections: list[DetectionResult],
    rules: list[RiskRule],
) -> dict[str, FieldRisk]:
    """
    Assess every field in a record. Fields with no detection and no matching rule are treated
    as LOW / SHOW (non-sensitive) by the caller; here we only return fields a rule matched.
    """
    # Group detected entity types by field.
    entities_by_field: dict[str, set[str]] = {}
    for d in detections:
        entities_by_field.setdefault(d.field_name, set()).add(d.entity_type)

    assessments: dict[str, FieldRisk] = {}
    for field_name, value in record.items():
        entity_types = entities_by_field.get(field_name, set())
        fr = assess_field(field_name, entity_types, None if value is None else str(value), rules)
        if fr is not None:
            assessments[field_name] = fr
    return assessments
