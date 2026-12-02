# Implementation Status

Last updated: 2026-12-02

This document tracks what is built, what is in progress, and what remains. It is a living
reference for the team and the project report. No legal compliance is claimed; the platform
demonstrates engineering practices aligned with India's DPDP Act, 2023.

## Overview

The platform is a web application that detects PII, classifies privacy risk, enforces role and
purpose based access control, and applies privacy enhancing transformations. One shared engine
powers three modes, each demonstrated on a different domain:

- Mode 1, Internal Privacy Protection, domain Hospital (Last Hope Hospital)
- Mode 2, Privacy Preserving Sharing, domain University (UPES Demo University)
- Mode 3, Privacy Preserving AI and Analytics, domain Banking (National Finance Bank)

## The core pipeline

Every mode runs through the same chain:

detect PII, classify risk, policy decision (role and purpose), transform (mask, pseudonymise,
generalize, synthesize), validate, audit.

The first three steps are shared code (pii_detection.py, risk_engine.py, policy_engine.py). Only
the transform, the endpoint, and the UI page differ per mode.

## Done

### Foundation and repository
- Monorepo layout: backend (FastAPI), frontend (React and Vite), docker, docs.
- Dependency management with uv and pyproject; editable install works.
- Git repository connected to GitHub with staged, descriptive commits.
- .gitignore keeps secrets and local databases out of version control.

### Database
- 18 SQLAlchemy tables covering organizations, users, roles, RBAC permissions, datasets,
  detections, configurable risk rules, access decisions, transformation jobs, and audit events.
- Portable across SQLite (development) and PostgreSQL (production) with no model changes.
- Alembic configured for migrations.

### Security and auth
- Argon2id password hashing (passwords are never stored or logged in plaintext).
- JWT access and refresh tokens, with per token identifiers for revocation.
- Redis backed token blacklist with graceful fallback when Redis is absent.
- Server side RBAC on every protected route.

### Onboarding flow (new)
- Landing page to choose a mode before anything starts.
- Institution selection per mode (one institution each for now).
- Login with username and password, plus one click demo roles.
- Signup gated by a per institution registration key; the chosen role cannot be an admin role.

### Engines
- PII detection: regex detectors plus optional spaCy NER, with a regex only fallback.
- Risk engine: data driven rules (field name, entity type, regex), admin editable.
- Policy engine: resolves role, purpose, and risk into allow, mask, restrict, or deny, with
  explicit permissions overriding the risk ceiling and deny by default for undeclared purposes.

### Mode 1, Internal Privacy Protection
- Role aware record view: the same record masked differently per role.
- Masking service for phone, email, date of birth, name, generic, plus restricted and denied
  placeholders.
- Every access is written to the audit log with metadata only, never raw PII.

### Mode 2, Privacy Preserving Sharing
- Transform service: pseudonymise (stable tokens), remove, generalize (numeric banding).
- Auto suggested field plan from risk and detected PII; name fields are protected even without
  the NER model.
- Release validation re scans the output to catch leaked direct identifiers.
- Endpoints for preview, create release (writes CSV), list, and download.

### Mode 3, Privacy Preserving AI and Analytics
- Synthetic data generation that preserves category frequencies, numeric mean and spread, and
  date ranges, while replacing PII with fresh fakes and breaking one to one links.
- Differential privacy queries (count and average) with calibrated Laplace noise under a per
  user and dataset epsilon budget that refuses once exhausted.

### Frontend
- Login, landing, institution select, and signup screens.
- One page per mode, with the app routing each user to the mode that matches their institution.
- Clean styling for a demo, including decision badges and before and after previews.

### Tests
- 48 automated tests covering detection, the risk and policy engines, masking, sharing
  transforms, synthetic generation, differential privacy and budget, and the signup flow.

## Pending and next

Short term:
- Admin panel to edit risk rules and role policies through the UI (makes the configurable design
  visible during evaluation).
- DPDP compliance dashboard that aggregates from the audit log.
- Retention enforcement (datasets already carry an expiry; a job to act on it is pending).

Medium term:
- Wire PostgreSQL and Redis for the heavy path, and finalize the full docker compose for CI.
- GitHub Actions for continuous integration (run tests on every push).
- Expand automated test coverage (API level and end to end).

Later:
- Per person invite tokens or email domain verification, as a stronger alternative to the shared
  institution key.
- spaCy model bundling or a setup step, to enable name and location NER by default.
- Hosting with Caddy for automatic HTTPS and a free tier host or a tunnel.

## How to run

See the README for full steps. In short: install backend dependencies, seed the database, run
uvicorn, then install and run the frontend dev server. No Docker, Redis, or PostgreSQL is needed
for the demo (SQLite and a regex only detector are the defaults).

## Demo access

All demo accounts use the password Demo@1234. Institution signup keys are printed by the seed
script, for example Last Hope Hospital uses LASTHOPE-HMS-2024.
