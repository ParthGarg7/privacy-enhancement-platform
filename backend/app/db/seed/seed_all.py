"""
Seed the database with everything needed to demo all three modes:

  * 3 organizations (hospital / university / banking)
  * roles per organization (from role_policies.json)
  * one demo user per role (Argon2-hashed password)
  * global risk rules per domain (risk_rules.json)
  * role policies (risk-ceiling fallback) and explicit field permissions
  * a demo dataset of synthetic records per organization

Run it with:   uv run python -m app.db.seed.seed_all   (or: python -m app.db.seed.seed_all)

This DROPS and recreates all tables for a clean demo state. It refuses to run when
ENVIRONMENT=production, so it can never wipe a real deployment -- unless ALLOW_PRODUCTION_SEED=true
is set, which is the opt-in for a demo deployment whose database is a throwaway meant to be seeded.
"""
from __future__ import annotations

import json
import random
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import inspect

from app.core.config import settings
from app.core.security import hash_password
from app.db.base import Base, SessionLocal, engine
from app.db import models  # noqa: F401  (populate metadata)
from app.db.models import (
    Dataset,
    DatasetRecord,
    Organization,
    RiskRule,
    Role,
    RoleFieldPermission,
    RolePolicy,
    User,
)
from app.db.models.enums import DomainType, FieldAction, MatchType, RiskLevel, SourceType
from app.db.seed import demo_data
from app.db.seed.demo_data import GENERATORS

# Directory holding the JSON seed files.
_DATA_DIR = Path(__file__).parent / "data"

# Default password for ALL demo accounts (demo only — stated openly in docs/README).
DEMO_PASSWORD = "Demo@1234"

# How many synthetic records to create per organization. Banking (Mode 3) gets more, and a
# FIXED seed, so the synthetic-data/DP demo has a large, stable dataset that looks the same
# every time you reseed — not a different random sample each run.
RECORDS_PER_ORG = 25
RECORDS_PER_ORG_BY_DOMAIN = {"banking": 200}
BANKING_SEED = 20261207


def _load(name: str) -> dict:
    """Load a JSON seed file from the data directory."""
    with open(_DATA_DIR / name, encoding="utf-8") as f:
        return json.load(f)


def _slug(text: str) -> str:
    """Turn a role name into a username-safe slug, e.g. 'Billing Admin' -> 'billing_admin'."""
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def seed() -> None:
    if settings.ENVIRONMENT.lower() == "production" and not settings.ALLOW_PRODUCTION_SEED:
        raise SystemExit(
            "Refusing to seed: ENVIRONMENT=production (this drops all tables). "
            "If this is a demo deployment with a throwaway database, set ALLOW_PRODUCTION_SEED=true."
        )

    print("Dropping and recreating all tables...")
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    risk_rules = _load("risk_rules.json")
    role_policies = _load("role_policies.json")
    field_perms = _load("role_field_permissions.json")

    # Human-readable org names per domain.
    org_names = {
        "hospital": "Last Hope Hospital",
        "university": "Central University",
        "banking": "National Finance Bank",
    }
    # Shared signup keys per institution (demo values). A new member must enter the matching
    # key to register. Printed at the end of seeding so the team can test signup.
    org_keys = {
        "hospital": "LASTHOPE-HMS-2024",
        "university": "UPES-REG-2024",
        "banking": "NFB-SEC-2024",
    }

    db = SessionLocal()
    created_accounts: list[tuple[str, str, str]] = []  # (domain, username, role)

    try:
        for domain, (dataset_type, generator) in GENERATORS.items():
            # --- Organization ---
            org = Organization(name=org_names[domain], domain_type=DomainType(domain),
                               registration_key=org_keys[domain])
            db.add(org)
            db.flush()  # assigns org.id

            # --- Global risk rules for this domain (org_id = None means shared default) ---
            for rule in risk_rules.get(domain, []):
                db.add(RiskRule(
                    org_id=None,
                    domain_type=domain,
                    match_type=MatchType(rule["match_type"]),
                    match_value=rule["match_value"],
                    risk_level=RiskLevel(rule["risk_level"]),
                    default_action=FieldAction(rule["default_action"]),
                    is_active=True,
                    description=rule.get("description"),
                ))

            # --- Roles + their policies + demo users ---
            roles_by_name: dict[str, Role] = {}
            demo_users_by_role: dict[str, User] = {}
            for policy in role_policies.get(domain, []):
                role_name = policy["role"]
                if role_name not in roles_by_name:
                    role = Role(org_id=org.id, name=role_name,
                                description=f"{role_name} at {org.name}")
                    db.add(role)
                    db.flush()
                    roles_by_name[role_name] = role

                    # One demo user per role.
                    username = _slug(role_name)
                    user = User(
                        org_id=org.id,
                        username=username,
                        email=f"{username}@{domain}.demo",
                        password_hash=hash_password(DEMO_PASSWORD),
                        full_name=role_name,
                    )
                    user.roles.append(role)
                    db.add(user)
                    created_accounts.append((domain, username, role_name))
                    demo_users_by_role[role_name] = user

                # Role policy (risk ceiling fallback).
                db.add(RolePolicy(
                    role_id=roles_by_name[role_name].id,
                    purpose=policy["purpose"],
                    max_risk_level=RiskLevel(policy["max_risk_level"]),
                ))

            # --- Explicit field permissions (currently hospital/patient_record only) ---
            perms_for_type = field_perms.get(dataset_type, {})
            for role_name, field_map in perms_for_type.items():
                role = roles_by_name.get(role_name)
                if not role:
                    continue
                for field_name, action in field_map.items():
                    db.add(RoleFieldPermission(
                        role_id=role.id,
                        dataset_type=dataset_type,
                        field_name=field_name,
                        action=FieldAction(action),
                    ))

            # --- Demo dataset of synthetic records ---
            dataset = Dataset(
                org_id=org.id,
                name=f"{org_names[domain]} - demo {dataset_type}s",
                dataset_type=dataset_type,
                source_type=SourceType.MANUAL_ENTRY,
                retention_expires_at=datetime.now(timezone.utc) + timedelta(days=30),
            )
            db.add(dataset)
            db.flush()

            record_count = RECORDS_PER_ORG_BY_DOMAIN.get(domain, RECORDS_PER_ORG)
            if domain == "banking":
                # Fixed seed -> the same 200 "random" transactions every time this is run,
                # instead of a fresh random sample each reseed.
                random.seed(BANKING_SEED)
                demo_data.fake.seed_instance(BANKING_SEED)
            created_records = [DatasetRecord(dataset_id=dataset.id, raw_data=generator())
                               for _ in range(record_count)]
            db.add_all(created_records)
            db.flush()

            # The demo "Patient" account (if this domain has one) is a self-service login: it
            # should see exactly one record, as if it were their own, not browse all of them.
            patient_user = demo_users_by_role.get("Patient")
            if patient_user is not None and created_records:
                patient_user.linked_record_id = created_records[0].id

            print(f"  seeded {domain}: org, {len(roles_by_name)} roles, "
                  f"{len(risk_rules.get(domain, []))} rules, {record_count} records")

        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    # Print demo credentials so the team can log in during the demo.
    print("\nSeed complete. Demo accounts (password for all: "
          f"{DEMO_PASSWORD}):")
    print(f"  {'domain':<12}{'username':<22}{'role'}")
    for domain, username, role in created_accounts:
        print(f"  {domain:<12}{username:<22}{role}")

    # Print institution signup keys (needed to register a new member).
    print("\nInstitution signup keys (enter when registering a new member):")
    for domain, name in org_names.items():
        print(f"  {name:<24}{org_keys[domain]}")


def database_is_empty() -> bool:
    """True if the schema/demo data has not been created yet (no ``users`` table, or no users).

    Used to decide whether to auto-seed on startup WITHOUT wiping an already-populated database.
    This matters most for a persistent backend like PostgreSQL: re-running the destructive seed
    (which drops every table) on each restart would destroy real data. With this check, seeding
    happens once on a fresh database and is skipped forever after.
    """
    insp = inspect(engine)
    if not insp.has_table(User.__tablename__):
        return True
    db = SessionLocal()
    try:
        return db.query(User).first() is None
    finally:
        db.close()


def seed_if_empty() -> None:
    """Seed only when the database is empty; otherwise leave existing data untouched."""
    if not database_is_empty():
        print("Database already contains data -- skipping seed (existing data left untouched).")
        return
    seed()


if __name__ == "__main__":
    import sys

    # `--if-empty` seeds only a fresh database (safe to run on every startup, SQLite or Postgres).
    # Without it, seeding is unconditional (the destructive drop-and-recreate used for a clean
    # local reset).
    if "--if-empty" in sys.argv:
        seed_if_empty()
    else:
        seed()
