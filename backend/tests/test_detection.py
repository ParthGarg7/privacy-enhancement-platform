"""
Unit tests for the PII detection service.

These test the regex layer only (deterministic, no model needed), so they pass in CI without
the spaCy model installed. NER behaviour is exercised separately when the model is present.
"""
from __future__ import annotations

from app.services.pii_detection import detect_in_value, detect_in_record


def _types(results):
    """Helper: set of entity types from a detection list."""
    return {r.entity_type for r in results}


def test_detects_email():
    results = detect_in_value("email", "ananya.sharma@example.com")
    assert "EMAIL" in _types(results)


def test_detects_phone():
    results = detect_in_value("phone", "+91-98765-43210")
    assert "PHONE" in _types(results)


def test_detects_aadhaar():
    results = detect_in_value("aadhaar_number", "1234-5678-9012")
    assert "AADHAAR" in _types(results)


def test_detects_pan():
    results = detect_in_value("pan", "ABCDE1234F")
    assert "PAN" in _types(results)


def test_detects_account_number():
    results = detect_in_value("account_number", "1234567890123456")
    assert "ACCOUNT_NUMBER" in _types(results)


def test_plain_text_has_no_structured_pii():
    # A low-risk category value should not trip the structured detectors.
    results = detect_in_value("merchant_category", "Electronics")
    assert _types(results).isdisjoint({"EMAIL", "PHONE", "AADHAAR", "PAN", "ACCOUNT_NUMBER"})


def test_detect_in_record_covers_multiple_fields():
    record = {
        "full_name": "Rahul Mehra",
        "email": "rahul@example.com",
        "phone": "+91-98765-43210",
        "merchant_category": "Groceries",
    }
    results = detect_in_record(record)
    found = _types(results)
    # Structured PII must be found regardless of whether NER is available.
    assert "EMAIL" in found
    assert "PHONE" in found
    # Every detection must carry the field it came from.
    assert all(r.field_name for r in results)
