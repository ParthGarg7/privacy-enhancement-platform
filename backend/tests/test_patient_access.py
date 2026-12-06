"""
Integration tests for the Mode 1 "Patient" self-service login (Task: add a patient demo role).

A Patient login is record-scoped, not role/purpose-scoped like staff: it must see exactly
ONE record (its own, via User.linked_record_id) and never be able to browse or guess its way
into any other record in the hospital dataset.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db.base import SessionLocal
from app.db.models import DatasetRecord, Organization, User
from app.db.seed import seed_all


@pytest.fixture(scope="module", autouse=True)
def seeded():
    seed_all.seed()
    yield


@pytest.fixture()
def client():
    return TestClient(app)


def _login(client, username, password="Demo@1234"):
    res = client.post("/api/auth/login", json={"username_or_email": username, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_patient_demo_account_exists_and_is_linked(client):
    db = SessionLocal()
    user = db.query(User).filter(User.username == "patient").first()
    assert user is not None, "seed should create a 'patient' demo account (slug of role 'Patient')"
    assert any(r.name == "Patient" for r in user.roles)
    assert user.linked_record_id is not None
    record = db.get(DatasetRecord, user.linked_record_id)
    assert record is not None
    db.close()


def test_patient_cannot_self_register(client):
    db = SessionLocal()
    org_id = db.query(Organization).filter_by(domain_type="hospital").first().id
    db.close()
    res = client.post("/api/auth/signup", json={
        "org_id": org_id, "username": "sneakypatient", "password": "Secret123",
        "full_name": "Sneaky", "role_name": "Patient", "registration_key": "LASTHOPE-HMS-2024",
    })
    assert res.status_code == 403


def test_patient_excluded_from_signup_role_list(client):
    db = SessionLocal()
    org_id = db.query(Organization).filter_by(domain_type="hospital").first().id
    db.close()
    roles = client.get(f"/api/institutions/{org_id}/roles").json()
    assert "Patient" not in roles
    assert "Doctor" in roles  # sanity: other roles still listed


def test_patient_sees_exactly_one_record(client):
    token = _login(client, "patient")
    db = SessionLocal()
    dataset_id = db.query(DatasetRecord).join(DatasetRecord.dataset).first().dataset_id
    db.close()
    res = client.get(f"/api/datasets/{dataset_id}/records", headers=_auth(token))
    assert res.status_code == 200
    records = res.json()
    assert len(records) == 1
    assert records[0]["label"] == "My record"


def test_patient_can_view_own_record(client):
    token = _login(client, "patient")
    db = SessionLocal()
    own_record_id = db.query(User).filter(User.username == "patient").first().linked_record_id
    db.close()
    res = client.get(f"/api/records/{own_record_id}", headers=_auth(token))
    assert res.status_code == 200
    body = res.json()
    assert "Patient" in body["viewer_roles"]
    # A patient sees every field of their own record in full — no masking/restriction.
    by_field = {f["field_name"]: f["decision"] for f in body["fields"]}
    assert all(decision == "allow" for decision in by_field.values()), by_field
    assert by_field["aadhaar_number"] == "allow"
    assert by_field["emergency_contact"] == "allow"
    assert by_field["diagnosis"] == "allow"


def test_patient_cannot_view_other_records(client):
    token = _login(client, "patient")
    db = SessionLocal()
    patient_user = db.query(User).filter(User.username == "patient").first()
    other_record = db.query(DatasetRecord).filter(
        DatasetRecord.id != patient_user.linked_record_id
    ).first()
    assert other_record is not None
    other_id = other_record.id
    db.close()

    res = client.get(f"/api/records/{other_id}", headers=_auth(token))
    assert res.status_code == 404

    # And can't discover it via the records list either.
    res2 = client.get(f"/api/datasets/{other_record.dataset_id}/records", headers=_auth(token))
    assert res2.status_code == 200
    ids = [r["id"] for r in res2.json()]
    assert other_id not in ids
