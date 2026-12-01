"""Unit tests for the masking/transformation helpers."""
from __future__ import annotations

from app.db.models.enums import PolicyDecisionEnum
from app.services.transformation import (
    DENIED_PLACEHOLDER,
    RESTRICTED_PLACEHOLDER,
    mask_value,
    render_value,
)


def test_mask_email_keeps_domain():
    assert mask_value("email", "ananya.sharma@example.com") == "a****@example.com"


def test_mask_phone_keeps_last_four():
    masked = mask_value("phone", "+91-98765-43210")
    assert masked.endswith("3210")
    assert "98765" not in masked


def test_mask_date_keeps_day_only():
    assert mask_value("date_of_birth", "1992-03-15") == "****-**-15"


def test_mask_name_keeps_initials():
    assert mask_value("full_name", "Ananya Sharma") == "A***** S*****"


def test_mask_generic_reveals_last_four():
    assert mask_value("insurance_policy_no", "POL-9988776655").endswith("6655")


def test_render_allow_returns_raw():
    assert render_value("gender", "Female", PolicyDecisionEnum.ALLOW) == "Female"


def test_render_restrict_and_deny_placeholders():
    assert render_value("diagnosis", "X", PolicyDecisionEnum.RESTRICT) == RESTRICTED_PLACEHOLDER
    assert render_value("diagnosis", "X", PolicyDecisionEnum.DENY) == DENIED_PLACEHOLDER


def test_render_mask_uses_entity_hint_when_no_field_hint():
    # Unknown field name, but entity type says PHONE -> phone masking applies.
    out = render_value("contact_value", "+91-98765-43210", PolicyDecisionEnum.MASK, {"PHONE"})
    assert out.endswith("3210")
