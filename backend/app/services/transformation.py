"""
Transformation / masking helpers for Mode 1 (internal privacy protection).

Given a policy decision for a field, produce the value the user should actually SEE:
  - ALLOW    -> the real value
  - MASK     -> a partially-obscured value (format depends on the kind of data)
  - RESTRICT -> a "[RESTRICTED]" placeholder (field exists but this role may not see it)
  - DENY     -> a "[NO ACCESS]" placeholder

Masking keeps just enough to be useful (e.g. last 4 digits of a phone) without exposing the
sensitive whole. These are display transformations only; the raw value never leaves the server
for a masked/restricted field.
"""
from __future__ import annotations

import re

from app.db.models.enums import PolicyDecisionEnum

RESTRICTED_PLACEHOLDER = "[RESTRICTED]"
DENIED_PLACEHOLDER = "[NO ACCESS]"


def _mask_email(value: str) -> str:
    """ananya.sharma@example.com -> a****@example.com"""
    match = re.match(r"^([^@]+)@(.+)$", value)
    if not match:
        return _mask_generic(value)
    local, domain = match.groups()
    first = local[0] if local else "*"
    return f"{first}****@{domain}"


def _mask_phone(value: str) -> str:
    """Keep the last 4 digits, mask the rest: +91-98765-43210 -> +91-*****-*3210"""
    digits = [c for c in value if c.isdigit()]
    if len(digits) < 4:
        return _mask_generic(value)
    keep_from = len(digits) - 4
    out, seen = [], 0
    for ch in value:
        if ch.isdigit():
            out.append(ch if seen >= keep_from else "*")
            seen += 1
        else:
            out.append(ch)
    return "".join(out)


def _mask_date(value: str) -> str:
    """Keep only the day: 1992-03-15 -> ****-**-15 (best-effort for ISO-like dates)."""
    parts = value.split("-")
    if len(parts) == 3:
        return f"****-**-{parts[2][:2]}"
    return _mask_generic(value)


def _mask_name(value: str) -> str:
    """Ananya Sharma -> A***** S***** (first letter of each word kept)."""
    def mask_word(w: str) -> str:
        return (w[0] + "*" * (len(w) - 1)) if len(w) > 1 else w
    return " ".join(mask_word(w) for w in value.split())


def _mask_generic(value: str) -> str:
    """Reveal the last 4 characters, mask the rest. Short values are fully masked."""
    if len(value) <= 4:
        return "*" * len(value)
    return "*" * (len(value) - 4) + value[-4:]


# Field-name hints -> masking style (checked before falling back to entity types).
_FIELD_HINTS = {
    "email": _mask_email,
    "phone": _mask_phone,
    "parent_phone": _mask_phone,
    "date_of_birth": _mask_date,
    "full_name": _mask_name,
    "parent_name": _mask_name,
    "treating_doctor": _mask_name,
    "account_holder": _mask_name,
    "recipient": _mask_name,
}

# Entity-type -> masking style (used when the field name gives no hint).
_ENTITY_MASKERS = {
    "EMAIL": _mask_email,
    "PHONE": _mask_phone,
    "PERSON": _mask_name,
}


def mask_value(field_name: str, value: str, entity_types: set[str] | None = None) -> str:
    """Pick the best masking style for a value based on its field name, then entity type."""
    if field_name in _FIELD_HINTS:
        return _FIELD_HINTS[field_name](value)
    for etype in entity_types or set():
        if etype in _ENTITY_MASKERS:
            return _ENTITY_MASKERS[etype](value)
    return _mask_generic(value)


def render_value(
    field_name: str,
    raw_value,
    decision: PolicyDecisionEnum,
    entity_types: set[str] | None = None,
) -> str:
    """Render the display value for a field given the policy decision."""
    if decision == PolicyDecisionEnum.ALLOW:
        return "" if raw_value is None else str(raw_value)
    if decision == PolicyDecisionEnum.MASK:
        return mask_value(field_name, "" if raw_value is None else str(raw_value), entity_types)
    if decision == PolicyDecisionEnum.RESTRICT:
        return RESTRICTED_PLACEHOLDER
    return DENIED_PLACEHOLDER  # DENY
