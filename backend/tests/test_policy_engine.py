"""
Unit tests for the policy engine.

Includes a scenario check that the hospital Receptionist vs Doctor views come out exactly as
designed in docs/01_scenarios_and_dpdp.md — this is the heart of Mode 1.
"""
from __future__ import annotations

from app.db.models.enums import FieldAction, PolicyDecisionEnum, RiskLevel
from app.services.policy_engine import (
    decide_field,
    merge_explicit_permissions,
    resolve_ceiling,
)


# ---- Explicit-permission resolution ----
def test_explicit_permission_takes_priority_over_ceiling():
    d = decide_field("diagnosis", RiskLevel.RESTRICTED,
                     explicit_action=FieldAction.SHOW, ceiling=RiskLevel.LOW)
    assert d.decision == PolicyDecisionEnum.ALLOW  # explicit SHOW wins despite restricted risk


def test_multi_role_merge_is_most_permissive():
    merged = merge_explicit_permissions([
        {"billing_amount": FieldAction.RESTRICT},
        {"billing_amount": FieldAction.SHOW},  # second role is more permissive
    ])
    assert merged["billing_amount"] == FieldAction.SHOW


# ---- Risk-ceiling fallback ----
def test_within_ceiling_is_allowed():
    d = decide_field("blood_group", RiskLevel.LOW, None, RiskLevel.MEDIUM)
    assert d.decision == PolicyDecisionEnum.ALLOW


def test_above_ceiling_is_masked():
    d = decide_field("phone", RiskLevel.HIGH, None, RiskLevel.MEDIUM)
    assert d.decision == PolicyDecisionEnum.MASK


def test_restricted_above_ceiling_is_restricted():
    d = decide_field("aadhaar_number", RiskLevel.RESTRICTED, None, RiskLevel.HIGH)
    assert d.decision == PolicyDecisionEnum.RESTRICT


def test_no_policy_denies_by_default():
    # No explicit permission and no ceiling (purpose not covered) -> deny.
    d = decide_field("anything", RiskLevel.LOW, None, None)
    assert d.decision == PolicyDecisionEnum.DENY


def test_unassessed_field_treated_as_low():
    d = decide_field("notes", None, None, RiskLevel.LOW)
    assert d.decision == PolicyDecisionEnum.ALLOW


def test_resolve_ceiling_picks_highest():
    assert resolve_ceiling([RiskLevel.LOW, RiskLevel.HIGH, RiskLevel.MEDIUM]) == RiskLevel.HIGH
    assert resolve_ceiling([]) is None


# ---- Scenario check: hospital Receptionist vs Doctor (explicit perms from seed) ----
# These mirror docs/01: receptionist sees identity but not medical; doctor sees medical but
# not financial/aadhaar. We encode the explicit maps the seed would load.
RECEPTIONIST = {
    "full_name": FieldAction.SHOW, "diagnosis": FieldAction.RESTRICT,
    "phone": FieldAction.MASK, "aadhaar_number": FieldAction.RESTRICT,
}
DOCTOR = {
    "full_name": FieldAction.SHOW, "diagnosis": FieldAction.SHOW,
    "phone": FieldAction.MASK, "aadhaar_number": FieldAction.RESTRICT,
}


def _decide(perms, field, risk):
    return decide_field(field, risk, perms.get(field), ceiling=RiskLevel.LOW).decision


def test_receptionist_cannot_see_diagnosis_but_doctor_can():
    assert _decide(RECEPTIONIST, "diagnosis", RiskLevel.RESTRICTED) == PolicyDecisionEnum.RESTRICT
    assert _decide(DOCTOR, "diagnosis", RiskLevel.RESTRICTED) == PolicyDecisionEnum.ALLOW


def test_neither_sees_aadhaar_but_both_see_name():
    for perms in (RECEPTIONIST, DOCTOR):
        assert _decide(perms, "aadhaar_number", RiskLevel.RESTRICTED) == PolicyDecisionEnum.RESTRICT
        assert _decide(perms, "full_name", RiskLevel.HIGH) == PolicyDecisionEnum.ALLOW
        assert _decide(perms, "phone", RiskLevel.HIGH) == PolicyDecisionEnum.MASK
