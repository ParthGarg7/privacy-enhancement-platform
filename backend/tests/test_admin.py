"""Integration tests for the Mode 1 admin access-control matrix."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db.seed import seed_all

DEMO_PW = "Demo@1234"


@pytest.fixture(scope="module", autouse=True)
def seeded():
    seed_all.seed()
    yield


@pytest.fixture()
def client():
    return TestClient(app)


def _auth(client, username):
    tok = client.post("/api/auth/login",
                      json={"username_or_email": username, "password": DEMO_PW}).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def _first_record(client, headers):
    did = client.get("/api/datasets", headers=headers).json()[0]["id"]
    return client.get(f"/api/datasets/{did}/records", headers=headers).json()[0]["id"]


def _decision(client, headers, rid, field):
    v = client.get(f"/api/records/{rid}", headers=headers).json()
    return next(f["decision"] for f in v["fields"] if f["field_name"] == field)


def test_admin_can_read_matrix(client):
    m = client.get("/api/admin/field-matrix", headers=_auth(client, "hospital_admin"))
    assert m.status_code == 200
    data = m.json()
    assert "Nurse" in data["roles"]
    assert any(f["name"] == "diagnosis" for f in data["fields"])


def test_non_admin_cannot_read_matrix(client):
    assert client.get("/api/admin/field-matrix", headers=_auth(client, "nurse")).status_code == 403


def test_admin_change_reflects_in_record_view(client):
    admin = _auth(client, "hospital_admin")
    nurse = _auth(client, "nurse")
    rid = _first_record(client, nurse)

    assert _decision(client, nurse, rid, "diagnosis") == "restrict"  # seeded default

    r = client.put("/api/admin/field-matrix", headers=admin,
                   json={"updates": [{"role_name": "Nurse", "field_name": "diagnosis", "action": "show"}]})
    assert r.status_code == 200
    assert r.json()["matrix"]["Nurse"]["diagnosis"] == {"action": "show", "explicit": True}
    assert _decision(client, nurse, rid, "diagnosis") == "allow"  # change took effect


def test_inherit_clears_override(client):
    admin = _auth(client, "hospital_admin")
    client.put("/api/admin/field-matrix", headers=admin,
               json={"updates": [{"role_name": "Nurse", "field_name": "phone", "action": "show"}]})
    m = client.get("/api/admin/field-matrix", headers=admin).json()
    assert m["matrix"]["Nurse"]["phone"]["explicit"] is True

    client.put("/api/admin/field-matrix", headers=admin,
               json={"updates": [{"role_name": "Nurse", "field_name": "phone", "action": "inherit"}]})
    m2 = client.get("/api/admin/field-matrix", headers=admin).json()
    assert m2["matrix"]["Nurse"]["phone"]["explicit"] is False  # override cleared
