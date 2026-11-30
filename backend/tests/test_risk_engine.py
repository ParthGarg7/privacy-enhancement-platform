"""Unit tests for the risk engine's rule-matching and priority logic."""
from __future__ import annotations

from app.db.models import RiskRule
from app.db.models.enums import FieldAction, MatchType, RiskLevel
from app.services.risk_engine import assess_field


def _rule(match_type, match_value, risk, action, org_id=None):
    """Build an in-memory RiskRule (no DB needed for these tests)."""
    return RiskRule(
        org_id=org_id,
        domain_type="hospital",
        match_type=match_type,
        match_value=match_value,
        risk_level=risk,
        default_action=action,
        is_active=True,
    )


def test_field_name_match_beats_entity_type():
    rules = [
        _rule(MatchType.ENTITY_TYPE, "PERSON", RiskLevel.HIGH, FieldAction.MASK),
        _rule(MatchType.FIELD_NAME, "diagnosis", RiskLevel.RESTRICTED, FieldAction.RESTRICT),
    ]
    fr = assess_field("diagnosis", {"PERSON"}, "Type 2 Diabetes", rules)
    assert fr is not None
    assert fr.risk_level == RiskLevel.RESTRICTED  # field_name rule wins
    assert fr.matched_by == "field_name"


def test_entity_type_match_when_no_field_rule():
    rules = [_rule(MatchType.ENTITY_TYPE, "EMAIL", RiskLevel.HIGH, FieldAction.MASK)]
    fr = assess_field("contact", {"EMAIL"}, "a@b.com", rules)
    assert fr is not None
    assert fr.risk_level == RiskLevel.HIGH


def test_regex_fallback_match():
    rules = [_rule(MatchType.REGEX_PATTERN, r"\d{4}-\d{4}-\d{4}", RiskLevel.RESTRICTED, FieldAction.RESTRICT)]
    fr = assess_field("some_field", set(), "1234-5678-9012", rules)
    assert fr is not None
    assert fr.risk_level == RiskLevel.RESTRICTED


def test_no_match_returns_none():
    rules = [_rule(MatchType.FIELD_NAME, "diagnosis", RiskLevel.RESTRICTED, FieldAction.RESTRICT)]
    assert assess_field("room_ward", set(), "Ward 3B", rules) is None


def test_org_specific_rule_wins_tie():
    # Same match_type/value; org-specific (org_id set) should win over global.
    rules = [
        _rule(MatchType.FIELD_NAME, "cgpa", RiskLevel.LOW, FieldAction.SHOW, org_id=None),
        _rule(MatchType.FIELD_NAME, "cgpa", RiskLevel.HIGH, FieldAction.MASK, org_id="org-123"),
    ]
    # risk_engine.load_active_rules sorts org-specific first; emulate that ordering here.
    rules.sort(key=lambda r: (0 if r.org_id else 1))
    fr = assess_field("cgpa", set(), "8.4", rules)
    assert fr.risk_level == RiskLevel.HIGH
