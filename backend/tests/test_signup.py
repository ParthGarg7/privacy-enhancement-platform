"""
Integration tests for institution selection and key-gated signup.

These seed a fresh DB and exercise the public onboarding endpoints end to end.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db.base import SessionLocal
from app.db.models import Organization
from app.db.seed import seed_all


@pytest.fixture(scope="module", autouse=True)
def seeded():
    seed_all.seed()
    yield


@pytest.fixture()
def client():
    return TestClient(app)


def _hospital(db):
    return db.query(Organization).filter_by(domain_type="hospital").first()


def test_list_institutions_by_mode(client):
    insts = client.get("/api/institutions", params={"mode": "1"}).json()
    assert any(i["name"] == "Last Hope Hospital" for i in insts)
    assert all(i["domain_type"] == "hospital" for i in insts)


def test_roles_exclude_admin(client):
    db = SessionLocal()
    org_id = _hospital(db).id
    db.close()
    roles = client.get(f"/api/institutions/{org_id}/roles").json()
    assert "Doctor" in roles
    assert all("admin" not in r.lower() for r in roles)  # Hospital Admin excluded


def test_signup_with_valid_key_succeeds(client):
    db = SessionLocal()
    org_id = _hospital(db).id
    db.close()
    res = client.post("/api/auth/signup", json={
        "org_id": org_id, "username": "newdoc1", "password": "Secret123",
        "full_name": "New Doctor", "role_name": "Doctor",
        "registration_key": "LASTHOPE-HMS-2024",
    })
    assert res.status_code == 201
    assert "access_token" in res.json()


def test_signup_with_wrong_key_rejected(client):
    db = SessionLocal()
    org_id = _hospital(db).id
    db.close()
    res = client.post("/api/auth/signup", json={
        "org_id": org_id, "username": "newdoc2", "password": "Secret123",
        "full_name": "New Doctor", "role_name": "Doctor",
        "registration_key": "WRONG-KEY",
    })
    assert res.status_code == 403


def test_signup_as_admin_blocked(client):
    db = SessionLocal()
    org_id = _hospital(db).id
    db.close()
    res = client.post("/api/auth/signup", json={
        "org_id": org_id, "username": "sneakyadmin", "password": "Secret123",
        "full_name": "Sneaky", "role_name": "Hospital Admin",
        "registration_key": "LASTHOPE-HMS-2024",
    })
    assert res.status_code == 403


def test_signup_duplicate_username_conflict(client):
    db = SessionLocal()
    org_id = _hospital(db).id
    db.close()
    body = {
        "org_id": org_id, "username": "dupuser", "password": "Secret123",
        "full_name": "Dup", "role_name": "Nurse", "registration_key": "LASTHOPE-HMS-2024",
    }
    assert client.post("/api/auth/signup", json=body).status_code == 201
    assert client.post("/api/auth/signup", json=body).status_code == 409
