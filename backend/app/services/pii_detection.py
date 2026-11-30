"""
PII detection service: regex detectors + optional spaCy NER.

Two layers:
  1. Regex detectors  -> deterministic, high-precision for structured PII (email, phone,
     Aadhaar, PAN, 16-digit account/card numbers). Always available.
  2. spaCy NER        -> finds PERSON / ORG / GPE (location) in free text. Optional: if the
     model isn't installed, detection falls back to regex only and the app still runs.

Output is a list of Detection-like dicts carrying entity TYPE, the field it came from, and a
confidence (None for deterministic regex). We deliberately DO NOT return the raw matched value,
so nothing downstream (logs, audit) is forced to handle raw PII.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.core.config import settings

# ---------------------------------------------------------------------------
# Regex detectors. Each maps an entity type to a compiled pattern.
# ---------------------------------------------------------------------------
REGEX_PATTERNS: dict[str, re.Pattern] = {
    "EMAIL": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    # Indian mobile numbers, with or without +91 and separators.
    "PHONE": re.compile(r"(?:\+?91[-\s]?)?\d{5}[-\s]?\d{5}"),
    # Aadhaar: 12 digits, usually grouped 4-4-4.
    "AADHAAR": re.compile(r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}\b"),
    # PAN: 5 letters, 4 digits, 1 letter.
    "PAN": re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
    # Bank account / card: 12-19 consecutive digits (checked after Aadhaar so 12-digit
    # grouped Aadhaar is caught by its own rule first).
    "ACCOUNT_NUMBER": re.compile(r"\b\d{12,19}\b"),
}

# Order matters: more specific patterns first so a value isn't mislabeled.
_REGEX_ORDER = ["EMAIL", "AADHAAR", "PAN", "ACCOUNT_NUMBER", "PHONE"]


@dataclass
class DetectionResult:
    """One detected entity within a field."""
    field_name: str
    entity_type: str
    confidence: float | None  # None for deterministic regex; 0..1 for NER


# ---------------------------------------------------------------------------
# spaCy NER (loaded lazily; optional).
# ---------------------------------------------------------------------------
_nlp = None
_nlp_tried = False

# spaCy entity label -> our normalized entity type.
_NER_LABEL_MAP = {
    "PERSON": "PERSON",
    "ORG": "ORG",
    "GPE": "LOCATION",   # geo-political entity (city, country)
    "LOC": "LOCATION",
}


def _get_nlp():
    """Load the spaCy model once. Returns None if unavailable (regex-only fallback)."""
    global _nlp, _nlp_tried
    if _nlp_tried:
        return _nlp
    _nlp_tried = True
    try:
        import spacy
        _nlp = spacy.load(settings.SPACY_MODEL)
    except Exception:
        _nlp = None  # model not installed; detection continues with regex only
    return _nlp


def _looks_structured(value: str) -> bool:
    """Skip NER on values that are clearly structured (emails, numbers) to cut noise."""
    return bool(re.search(r"[@\d]", value)) and not re.search(r"[A-Za-z]{3,}\s+[A-Za-z]{3,}", value)


def detect_in_value(field_name: str, value: str) -> list[DetectionResult]:
    """Run all detectors against a single field value and return detections (deduped by type)."""
    results: dict[str, DetectionResult] = {}

    # 1. Regex layer.
    for entity_type in _REGEX_ORDER:
        if REGEX_PATTERNS[entity_type].search(value):
            results[entity_type] = DetectionResult(field_name, entity_type, None)
            # Don't let a grouped Aadhaar also register as ACCOUNT_NUMBER, etc.
            if entity_type in ("EMAIL", "AADHAAR", "PAN"):
                break

    # 2. NER layer (only for text that looks like it could contain names/places).
    nlp = _get_nlp()
    if nlp is not None and not _looks_structured(value):
        try:
            doc = nlp(value)
            for ent in doc.ents:
                mapped = _NER_LABEL_MAP.get(ent.label_)
                if mapped and mapped not in results:
                    # spaCy doesn't expose a probability by default; use a fixed heuristic.
                    results[mapped] = DetectionResult(field_name, mapped, 0.85)
        except Exception:
            pass  # never let NER failure break detection

    return list(results.values())


def detect_in_record(record: dict) -> list[DetectionResult]:
    """
    Run detection across every string field of a record (e.g. one patient/student/transaction).
    Non-string values are coerced to string first.
    """
    detections: list[DetectionResult] = []
    for field_name, value in record.items():
        if value is None:
            continue
        detections.extend(detect_in_value(field_name, str(value)))
    return detections
