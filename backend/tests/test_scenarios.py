"""Unit tests for Mode 2 sharing scenarios (loader + the purpose-based field differences)."""
from __future__ import annotations

from app.services import sharing_scenarios


def test_three_scenarios_for_students():
    scenarios = sharing_scenarios.list_scenarios("student_record")
    ids = {s["id"] for s in scenarios}
    assert ids == {"placement", "competition", "certification"}
    # Each summary carries a purpose and a description.
    assert all(s["purpose"] and s["description"] for s in scenarios)


def test_unknown_dataset_type_has_no_scenarios():
    assert sharing_scenarios.list_scenarios("patient_record") == []


def test_placement_keeps_cgpa_but_certification_removes_it():
    placement = sharing_scenarios.plan_for("student_record", "placement")
    certification = sharing_scenarios.plan_for("student_record", "certification")
    assert placement["cgpa"]["action"] == "keep"
    assert certification["cgpa"]["action"] == "remove"


def test_certification_keeps_student_id_but_placement_pseudonymises():
    placement = sharing_scenarios.plan_for("student_record", "placement")
    certification = sharing_scenarios.plan_for("student_record", "certification")
    assert certification["student_id"]["action"] == "keep"
    assert placement["student_id"]["action"] == "pseudonymise"


def test_competition_is_minimal():
    plan = sharing_scenarios.plan_for("student_record", "competition")
    # Competition shares only name, email, department, semester (plus a pseudonymised id).
    kept = {f for f, spec in plan.items() if spec["action"] in ("keep", "pseudonymise")}
    assert kept == {"student_id", "full_name", "email", "department", "semester"}


def test_direct_identifiers_removed_everywhere():
    for sid in ("placement", "competition", "certification"):
        plan = sharing_scenarios.plan_for("student_record", sid)
        # Aadhaar and parent phone must be removed in every scenario.
        assert plan["aadhaar_number"]["action"] == "remove"
        assert plan["parent_phone"]["action"] == "remove"


def test_unknown_scenario_returns_empty_plan():
    assert sharing_scenarios.plan_for("student_record", "nope") == {}
