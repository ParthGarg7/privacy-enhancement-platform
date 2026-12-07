"""
Integration tests for the Mode 1 Receptionist "add new patient" intake form.

A Receptionist (and Hospital Admin) can register a new patient; the record is written
straight into dataset_records, so it shows up in the dataset's record list and is a normal,
persistent row like every other record (not an in-memory/preview thing).
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db.base import SessionLocal
from app.db.models import Dataset, DatasetRecord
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


INTAKE_PAYLOAD = {
    "full_name": "Test Patient",
    "date_of_birth": "1990-05-12",
    "gender": "Female",
    "phone": "+91-90000-00000",
    "email": "test.patient@example.com",
    "aadhaar_number": "1234-5678-9012",
    "emergency_contact": "Someone, +91-90000-11111",
    "room_ward": "Ward 2B, Bed 7",
}


def test_receptionist_can_register_a_new_patient(client):
    token = _login(client, "receptionist")
    db = SessionLocal()
    dataset_id = db.query(Dataset).filter(Dataset.dataset_type == "patient_record").first().id
    before = db.query(DatasetRecord).filter(DatasetRecord.dataset_id == dataset_id).count()
    db.close()

    res = client.post(f"/api/datasets/{dataset_id}/records", json=INTAKE_PAYLOAD, headers=_auth(token))
    assert res.status_code == 201, res.text
    new_id = res.json()["id"]

    db = SessionLocal()
    after = db.query(DatasetRecord).filter(DatasetRecord.dataset_id == dataset_id).count()
    record = db.get(DatasetRecord, new_id)
    db.close()
    assert after == before + 1
    assert record is not None
    assert record.raw_data["full_name"] == "Test Patient"
    assert record.raw_data["patient_id"].startswith("PAT-")
    # Clinical/billing fields the Receptionist can't view are left as placeholders, not blank.
    assert record.raw_data["diagnosis"] == "Pending clinical assessment"


def test_new_patient_shows_up_in_record_list(client):
    token = _login(client, "receptionist")
    db = SessionLocal()
    dataset_id = db.query(Dataset).filter(Dataset.dataset_type == "patient_record").first().id
    db.close()

    res = client.post(f"/api/datasets/{dataset_id}/records", json=INTAKE_PAYLOAD, headers=_auth(token))
    new_id = res.json()["id"]

    res2 = client.get(f"/api/datasets/{dataset_id}/records", headers=_auth(token))
    ids = [r["id"] for r in res2.json()]
    assert new_id in ids


def test_non_receptionist_cannot_register_a_patient(client):
    token = _login(client, "nurse")
    db = SessionLocal()
    dataset_id = db.query(Dataset).filter(Dataset.dataset_type == "patient_record").first().id
    db.close()

    res = client.post(f"/api/datasets/{dataset_id}/records", json=INTAKE_PAYLOAD, headers=_auth(token))
    assert res.status_code == 403
