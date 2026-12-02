"""
Mode 2 — Privacy-preserving data sharing (release candidate generation).

Given a dataset, produce a transformed copy that is safe to share externally. Each field is
handled by one of four actions:
    keep          -> value passes through unchanged
    pseudonymise  -> replace with a stable, non-identifying token (consistent within a release)
    remove        -> drop the field entirely
    generalize    -> coarsen a number into a band (e.g. 78 -> "70-80")

Workflow helpers:
    suggest_field_plan() -> auto-propose a plan from detections + risk (the UI pre-fills this)
    build_release()      -> apply a plan to all records, returning transformed rows
    validate_release()   -> re-detect PII on the output to catch leaked direct identifiers
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field as dc_field

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import hmac as crypto_hmac

from app.services.pii_detection import detect_in_record
from app.services.risk_engine import FieldRisk

# The four sharing actions.
KEEP = "keep"
PSEUDONYMISE = "pseudonymise"
REMOVE = "remove"
GENERALIZE = "generalize"

SHARING_ACTIONS = {KEEP, PSEUDONYMISE, REMOVE, GENERALIZE}

# Entity types that are direct identifiers — their presence in OUTPUT is a validation failure.
_DIRECT_IDENTIFIERS = {"EMAIL", "PHONE", "AADHAAR", "PAN", "ACCOUNT_NUMBER"}

# Field names that are person names even when NER (spaCy) isn't available — so the suggestion
# engine still protects them in a regex-only setup.
_NAME_FIELDS = {
    "full_name", "parent_name", "treating_doctor", "account_holder", "recipient",
    "emergency_contact",
}


def _is_clean_numeric(value: str) -> bool:
    """True if the whole value is just a number (optionally with currency/%, commas)."""
    return bool(re.fullmatch(r"[₹$€£]?\s*[\d,]+(\.\d+)?\s*%?", value.strip()))


def _smart_bucket(field_name: str, value: str) -> int:
    """Pick a sensible generalization band width from the field name and magnitude."""
    if "percent" in field_name.lower() or value.strip().endswith("%"):
        return 10
    num_str = re.sub(r"[^\d.]", "", value)
    try:
        num = float(num_str)
    except ValueError:
        return 10
    if num < 20:      # e.g. CGPA (0-10), backlogs
        return 1
    if num < 1000:    # small counts
        return 100
    return 10 ** (len(str(int(num))) - 1)  # money-scale -> round band


@dataclass
class PseudonymMap:
    """Keeps pseudonyms stable within a single release (same value -> same token)."""
    salt: str
    secret: str = ""   # server secret that keys the HMAC for hashed pseudonyms
    _counters: dict[str, int] = dc_field(default_factory=dict)
    _seen: dict[tuple[str, str], str] = dc_field(default_factory=dict)

    def token_for(self, field_name: str, value: str, readable: bool) -> str:
        """Return a stable token for (field, value). Readable -> Field_001; else a short hash."""
        key = (field_name, value)
        if key in self._seen:
            return self._seen[key]
        if readable:
            n = self._counters.get(field_name, 0) + 1
            self._counters[field_name] = n
            label_base = re.sub(r"[^A-Za-z]", "", field_name).title() or "Entity"
            token = f"{label_base}_{n:03d}"
        else:
            # Keyed HMAC-SHA256 (cryptography): unlike a plain unkeyed hash, the token
            # cannot be reproduced by hashing a guessed value without the server secret.
            h = crypto_hmac.HMAC(self.secret.encode("utf-8"), hashes.SHA256())
            h.update((self.salt + value).encode("utf-8"))
            digest = h.finalize().hex()[:8].upper()
            token = f"{field_name.upper()[:4]}_{digest}"
        self._seen[key] = token
        return token


def _is_number_like(value: str) -> bool:
    return bool(re.search(r"\d", value))


def generalize_number(value: str, bucket_size: int) -> str:
    """Coarsen the numeric part of a value into a band of width bucket_size (e.g. 78 -> '70-80')."""
    digits = re.sub(r"[^\d.]", "", value)
    if not digits:
        return value
    try:
        num = float(digits)
    except ValueError:
        return value
    low = int(num // bucket_size) * bucket_size
    high = low + bucket_size
    # Preserve a leading currency symbol if present.
    prefix = value.strip()[0] if value.strip()[:1] in "₹$€£" else ""
    suffix = "%" if value.strip().endswith("%") else ""
    return f"{prefix}{low}-{prefix}{high}{suffix}"


def suggest_field_plan(
    sample_record: dict,
    detections,
    risk: dict[str, FieldRisk],
) -> dict[str, dict]:
    """
    Propose a per-field action from risk + detected entity types.

    Rules of thumb:
        restricted risk            -> remove
        direct identifier (email/phone/id numbers) -> remove
        PERSON name / *_id fields  -> pseudonymise
        medium numeric             -> generalize
        otherwise                  -> keep
    """
    entities_by_field: dict[str, set[str]] = {}
    for d in detections:
        entities_by_field.setdefault(d.field_name, set()).add(d.entity_type)

    plan: dict[str, dict] = {}
    for field_name, value in sample_record.items():
        ents = entities_by_field.get(field_name, set())
        fr = risk.get(field_name)
        level = fr.risk_level.value if fr else "low"

        action = KEEP
        params: dict = {}
        sval = str(value)
        if level == "restricted":
            action = REMOVE
        elif ents & {"EMAIL", "PHONE", "AADHAAR", "PAN"}:
            action = REMOVE
        elif "PERSON" in ents or field_name in _NAME_FIELDS \
                or field_name.endswith("_id") or field_name.endswith("id"):
            # Names and identifiers -> pseudonymise (works even without NER via _NAME_FIELDS).
            action = PSEUDONYMISE
            params = {"readable": True}
        elif level in ("medium", "high") and _is_clean_numeric(sval):
            action = GENERALIZE
            params = {"bucket_size": _smart_bucket(field_name, sval)}
        elif level == "high":
            # Any remaining high-risk field is pseudonymised rather than left in the clear.
            action = PSEUDONYMISE
            params = {"readable": True}
        plan[field_name] = {"action": action, **params}
    return plan


def apply_field(field_name: str, value, action: str, params: dict, pmap: PseudonymMap):
    """Apply one action to one field value. Returns the transformed value, or None to drop it."""
    if value is None:
        return None
    s = str(value)
    if action == KEEP:
        return value
    if action == REMOVE:
        return None
    if action == PSEUDONYMISE:
        return pmap.token_for(field_name, s, params.get("readable", True))
    if action == GENERALIZE:
        return generalize_number(s, int(params.get("bucket_size", 1000)))
    return value  # unknown action -> passthrough (defensive)


def build_release(
    records: list[dict],
    field_plan: dict[str, dict],
    salt: str,
    secret: str | None = None,
) -> list[dict]:
    """Apply the plan to every record, producing the transformed rows (removed fields dropped).

    `secret` keys the HMAC used for hashed pseudonyms; when omitted it is read from
    settings.PSEUDONYMISATION_SECRET so API callers need not pass it explicitly.
    """
    if secret is None:
        try:
            from app.core.config import settings
            secret = settings.PSEUDONYMISATION_SECRET
        except Exception:
            secret = ""
    pmap = PseudonymMap(salt=salt, secret=secret)
    out_rows: list[dict] = []
    for raw in records:
        row: dict = {}
        for field_name, value in raw.items():
            spec = field_plan.get(field_name, {"action": KEEP})
            new_value = apply_field(field_name, value, spec.get("action", KEEP), spec, pmap)
            if new_value is not None:  # REMOVE drops the field
                row[field_name] = new_value
        out_rows.append(row)
    return out_rows


def validate_release(out_rows: list[dict]) -> tuple[str, str]:
    """
    Re-run detection on the output. If direct identifiers survived, flag it.
    Returns (status, notes) where status is 'passed' | 'warning'.
    """
    leaked: set[str] = set()
    for row in out_rows[:200]:  # sample for speed
        for d in detect_in_record(row):
            if d.entity_type in _DIRECT_IDENTIFIERS:
                leaked.add(f"{d.field_name}:{d.entity_type}")
    if leaked:
        return "warning", "Possible direct identifiers remain: " + ", ".join(sorted(leaked))
    return "passed", ("Pseudonymisation does not guarantee anonymisation; re-identification may "
                      "be possible with external data.")
