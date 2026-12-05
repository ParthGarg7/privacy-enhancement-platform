"""
Mode 3 (part A) — synthetic data generation.

Produce fake rows that preserve the *shape* of a real dataset (category frequencies, numeric
mean/spread, date ranges) without copying any real individual:

  * PII fields (names, emails, phones, Aadhaar/PAN/account numbers) -> fresh Faker values
  * categorical fields  -> sampled by observed frequency
  * numeric fields      -> sampled from the observed mean/std, reformatted in the original style
  * date fields         -> random date within the observed range

This preserves marginal distributions (not cross-field correlations — a documented limitation),
and breaks any 1-to-1 link to a real record.
"""
from __future__ import annotations

import random
import re
import string
from collections import Counter
from datetime import date

from faker import Faker

from app.services.pii_detection import detect_in_record

fake = Faker("en_IN")

# Field names that are person names (checked before substring rules so "account_holder"
# is treated as a name, not an account number).
_NAME_FIELDS = {"full_name", "parent_name", "treating_doctor", "account_holder", "recipient"}
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _fake_for_entity(field_name: str, entity_types: set[str]) -> str:
    """
    Produce a fresh fake value appropriate to the field. Field name is checked FIRST (precise
    for our schema), entity type second. Name fields are matched before the 'account' substring
    rule so 'account_holder' becomes a name, not a number.
    """
    fn = field_name.lower()

    # --- field-name-first (precise) ---
    if fn in _NAME_FIELDS or "name" in fn:
        return fake.name()
    if "email" in fn:
        return fake.email()
    if "phone" in fn:
        return "+91-" + "".join(random.choices(string.digits, k=5)) + "-" + "".join(random.choices(string.digits, k=5))
    if "aadhaar" in fn:
        return "-".join("".join(random.choices(string.digits, k=4)) for _ in range(3))
    if fn == "pan":
        return ("".join(random.choices(string.ascii_uppercase, k=5))
                + "".join(random.choices(string.digits, k=4)) + random.choice(string.ascii_uppercase))
    if "account" in fn:
        return "".join(random.choices(string.digits, k=16))
    if fn.endswith("_id") or fn.endswith("id"):
        return field_name.upper().split("_")[0][:3] + "-" + "".join(random.choices(string.digits, k=8))

    # --- entity-type fallback (when the field name gives no hint) ---
    if "EMAIL" in entity_types:
        return fake.email()
    if "AADHAAR" in entity_types:
        return "-".join("".join(random.choices(string.digits, k=4)) for _ in range(3))
    if "PAN" in entity_types:
        return ("".join(random.choices(string.ascii_uppercase, k=5))
                + "".join(random.choices(string.digits, k=4)) + random.choice(string.ascii_uppercase))
    if "ACCOUNT_NUMBER" in entity_types:
        return "".join(random.choices(string.digits, k=16))
    if "PHONE" in entity_types:
        return "+91-" + "".join(random.choices(string.digits, k=5)) + "-" + "".join(random.choices(string.digits, k=5))
    return fake.name()  # PERSON / unknown -> a name is the safest fake


def _parse_number(value: str):
    """Extract (prefix, number, suffix) from a styled numeric string, or None if not numeric."""
    s = value.strip()
    if not re.fullmatch(r"[₹$€£]?\s*[\d,]+(\.\d+)?\s*%?", s):
        return None
    prefix = s[0] if s[:1] in "₹$€£" else ""
    suffix = "%" if s.endswith("%") else ""
    num = float(re.sub(r"[^\d.]", "", s))
    is_int = "." not in re.sub(r"[^\d.]", "", s)
    return prefix, num, suffix, is_int


def _format_number(prefix: str, num: float, suffix: str, is_int: bool) -> str:
    if is_int:
        return f"{prefix}{int(round(num)):,}{suffix}"
    return f"{prefix}{num:.2f}{suffix}"


def _is_pii_field(field_name: str, entity_types: set[str]) -> bool:
    """A field is PII if a RELIABLE (regex) detector flagged it OR its name identifies it as PII.

    We intentionally exclude NER-derived PERSON here: spaCy routinely tags short capitalised
    category labels (e.g. "UPI Transfer", "NEFT") as PERSON, which would make the synthetic
    generator replace whole categorical columns with fake names. Genuine name fields are already
    covered by the field-name rules below (account_holder, recipient, full_name, ...).
    """
    if entity_types & {"EMAIL", "PHONE", "AADHAAR", "PAN", "ACCOUNT_NUMBER"}:
        return True
    fn = field_name.lower()
    return (fn in _NAME_FIELDS or "name" in fn or "email" in fn or "phone" in fn
            or "aadhaar" in fn or fn == "pan" or "account" in fn
            or fn.endswith("_id") or fn.endswith("id"))


def _build_field_model(field_name: str, values: list, entity_types: set[str]):
    """Return a callable that generates one synthetic value for this field."""
    non_null = [str(v) for v in values if v is not None]

    # 1. PII -> fresh fakes (never resampled from real values).
    if _is_pii_field(field_name, entity_types):
        return lambda: _fake_for_entity(field_name, entity_types)

    # 2. Dates -> uniform within observed range.
    if non_null and all(_DATE_RE.match(v) for v in non_null):
        dates = [date.fromisoformat(v) for v in non_null]
        lo, hi = min(dates).toordinal(), max(dates).toordinal()
        return lambda: date.fromordinal(random.randint(lo, hi)).isoformat()

    # 3. Numeric -> sample from observed mean/std, clamp to observed range, keep style.
    parsed = [_parse_number(v) for v in non_null]
    if parsed and all(p is not None for p in parsed):
        nums = [p[1] for p in parsed]
        prefix, suffix, is_int = parsed[0][0], parsed[0][2], all(p[3] for p in parsed)
        mean = sum(nums) / len(nums)
        var = sum((x - mean) ** 2 for x in nums) / max(1, len(nums) - 1)
        std = var ** 0.5
        lo, hi = min(nums), max(nums)
        def gen_num():
            val = random.gauss(mean, std if std > 0 else 1)
            val = max(lo, min(hi, val))  # clamp to observed range
            return _format_number(prefix, val, suffix, is_int)
        return gen_num

    # 4. Categorical -> sample by observed frequency.
    counts = Counter(non_null)
    population = list(counts.keys())
    weights = [counts[v] for v in population]
    if not population:
        return lambda: ""
    return lambda: random.choices(population, weights=weights, k=1)[0]


def generate_synthetic(records: list[dict], n: int) -> list[dict]:
    """Generate `n` synthetic rows preserving the per-field distributions of `records`."""
    if not records:
        return []

    # Learn which fields carry which PII entity types (union across a sample).
    entities_by_field: dict[str, set[str]] = {}
    for rec in records[:50]:
        for d in detect_in_record(rec):
            entities_by_field.setdefault(d.field_name, set()).add(d.entity_type)

    # Build a generator per field.
    field_names = list(records[0].keys())
    models = {
        fname: _build_field_model(
            fname, [r.get(fname) for r in records], entities_by_field.get(fname, set())
        )
        for fname in field_names
    }

    return [{fname: models[fname]() for fname in field_names} for _ in range(n)]
