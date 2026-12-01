"""Unit tests for the Mode 2 sharing/transformation service."""
from __future__ import annotations

from app.services.sharing import (
    GENERALIZE,
    KEEP,
    PSEUDONYMISE,
    REMOVE,
    PseudonymMap,
    build_release,
    generalize_number,
    validate_release,
)


def test_pseudonym_is_stable_within_release():
    pmap = PseudonymMap(salt="s")
    a = pmap.token_for("full_name", "Kavya Nair", readable=True)
    b = pmap.token_for("full_name", "Kavya Nair", readable=True)
    c = pmap.token_for("full_name", "Rahul Mehra", readable=True)
    assert a == b          # same input -> same token
    assert a != c          # different input -> different token
    assert a.startswith("Fullname_")


def test_generalize_number_bands():
    assert generalize_number("78", 10) == "70-80"
    assert generalize_number("78%", 10) == "70-80%"
    out = generalize_number("₹2,34,500", 100000)
    assert out.startswith("₹200000-")


def test_build_release_removes_and_pseudonymises():
    records = [
        {"student_id": "STU-1", "full_name": "Kavya Nair", "aadhaar_number": "1234-5678-9012", "cgpa": 8.4},
        {"student_id": "STU-2", "full_name": "Kavya Nair", "aadhaar_number": "2222-3333-4444", "cgpa": 7.1},
    ]
    plan = {
        "student_id": {"action": PSEUDONYMISE, "readable": True},
        "full_name": {"action": PSEUDONYMISE, "readable": True},
        "aadhaar_number": {"action": REMOVE},
        "cgpa": {"action": KEEP},
    }
    out = build_release(records, plan, salt="x")
    # Aadhaar dropped entirely.
    assert all("aadhaar_number" not in row for row in out)
    # CGPA kept.
    assert out[0]["cgpa"] == 8.4
    # Same name in both rows -> same pseudonym (consistency).
    assert out[0]["full_name"] == out[1]["full_name"]
    # Different ids -> different pseudonyms.
    assert out[0]["student_id"] != out[1]["student_id"]


def test_validate_release_flags_leaked_identifier():
    # An email left in the output should be flagged.
    leaked_rows = [{"contact": "someone@example.com", "dept": "CS"}]
    status, notes = validate_release(leaked_rows)
    assert status == "warning"
    assert "EMAIL" in notes


def test_validate_release_passes_clean_output():
    clean_rows = [{"student": "Student_001", "cgpa": 8.4, "dept": "CS"}]
    status, _ = validate_release(clean_rows)
    assert status == "passed"


def test_generalize_action_constant_exposed():
    # Guard: the public action constants exist and are distinct.
    assert len({KEEP, PSEUDONYMISE, REMOVE, GENERALIZE}) == 4
