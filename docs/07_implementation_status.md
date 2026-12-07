# Implementation Status

Last updated: 2026-12-06

This document tracks what is built, what was intentionally descoped, and what remains. It is a
living reference for the team and the project report. No legal compliance is claimed; the
platform demonstrates engineering practices aligned with India's DPDP Act, 2023.

## Overview

The platform is a web application that detects PII, classifies privacy risk, enforces role- and
purpose-based access control, and applies privacy-enhancing transformations (PETs). One shared
engine powers three modes, each demonstrated on a different domain:

- **Mode 1 — Internal Privacy Protection** — domain Hospital (**Last Hope Hospital**)
- **Mode 2 — Privacy-Preserving Sharing** — domain University (**Central University**)
- **Mode 3 — Privacy-Preserving AI/Analytics** — domain Banking (**National Finance Bank**)

Each domain has one dedicated role for the project's demo (Receptionist/Nurse/Doctor/Billing
Admin/Hospital Admin for the hospital; a single Registrar for the university; a single Bank Data
Officer for the bank), keeping the demo deterministic while the hospital still shows the full
role-based masking matrix Mode 1 is built to demonstrate.

## The core pipeline

Every mode runs through the same chain:

detect PII → classify risk → policy decision (role + purpose) → transform (mask, pseudonymise,
generalize, or apply a PET) → validate → audit.

The first three steps are shared code (`pii_detection.py`, `risk_engine.py`, `policy_engine.py`).
Only the transform, the endpoint, and the UI page differ per mode.

## Done

### Foundation and repository
- Monorepo layout: `backend` (FastAPI), `frontend` (React + Vite), `docs`.
- Dependency management with `uv` + `pyproject.toml`; editable install works.
- `.gitignore` keeps secrets and the local SQLite database out of version control.
- 18 SQLAlchemy tables (organizations, users, roles, RBAC permissions, datasets, detections,
  configurable risk rules, access decisions, transformation jobs, audit events). Portable across
  SQLite (dev) and PostgreSQL (prod) with no model changes. Alembic is configured for migrations,
  though the demo path uses `seed_all.py`'s `drop_all`/`create_all` rather than a migration chain.

### Security and auth
- Argon2id password hashing (passwords are never stored or logged in plaintext).
- JWT access and refresh tokens, with per-token identifiers (`jti`) for revocation.
- Redis-backed JWT blacklist and Mode 3 privacy-budget cache — both **optional**: if Redis isn't
  running, the app falls back to an in-process equivalent. The Redis client fails fast (short
  connect timeout) and backs off for 15s after a failed attempt, so a missing Redis costs at most
  one slow-ish request, never a repeated per-request penalty.
- Server-side RBAC on every protected route (`require_roles(...)` / `get_current_user`).

### Onboarding flow
- Landing page to choose a mode, then an institution, then sign in.
- Login with username/password, plus quick-demo-access cards that **fill** the form with seeded
  credentials — the user still presses "Sign in" themselves (no silent auto-login).
- Signup gated by a per-institution registration key; the chosen role can never be an admin role.
  University (Mode 2) has no self-signup — its single Registrar role is provisioned only.
- Forgot-password shows an honest "contact your administrator" note (no self-service reset).
- Sign-out returns to the last institution's login screen (to pick another demo role), not the
  mode picker.

### Engines
- PII detection: regex detectors (email, phone, Aadhaar, PAN, account number) plus optional
  spaCy NER (PERSON/ORG/LOCATION), with a regex-only fallback when the model isn't installed.
  Detections are cached per record content, and the spaCy model is warmed at server startup
  rather than on the first request.
- Risk engine: data-driven rules (field name / entity type / regex), per-domain, seeded and
  admin-editable via the database.
- Policy engine: resolves role + purpose + risk into allow/mask/restrict/deny, with explicit
  per-role field permissions overriding the risk-ceiling fallback, and deny-by-default for an
  undeclared purpose.

### Mode 1 — Internal Privacy Protection (hospital)
- Role-aware record view: the same patient record renders differently per role (Receptionist,
  Nurse, Doctor, Billing Admin, Hospital Admin).
- Masking service for phone, email, date of birth, name, generic values, plus restricted/denied
  placeholders.
- **Admin access-control panel** (Hospital Admin only): a role × field matrix editor — every
  field (with its computed risk level) as a row, every role as a column, each cell set to
  Shown/Masked/Restricted/Hidden or left to Inherit the role's default risk ceiling. Edits write
  explicit `RoleFieldPermission` overrides, are audited, and take effect immediately the next
  time that role views a record.
- Every access is written to the audit log with metadata only, never raw PII.

### Mode 2 — Privacy-Preserving Sharing (university)
- Scenario-based release workflow (placement, competition, external certification) with a
  split-view workspace: raw data (internal only), live transformed data, and the release
  version that would actually be handed to the recipient.
- Transform service: pseudonymise (stable per-field tokens), remove, generalize (numeric
  banding) — editable live per field with **zero network round-trip** (the transform runs
  client-side, mirroring the backend's logic exactly; the authoritative CSV is still produced
  server-side on release).
- Auto-suggested field plan from risk + detected PII; name fields are protected even without the
  NER model.
- Release validation re-scans the output to catch any leaked direct identifiers.

### Mode 3 — Privacy-Preserving AI/Analytics (banking)
- **PET 1 — Synthetic data generation**: produces fake rows that preserve the real dataset's
  shape (category frequencies by observed weight, numeric mean/spread, date ranges) while
  replacing PII with fresh fake values and breaking any one-to-one link to a real customer.
  Categorical fields are protected from being misclassified as PII even when NER mistags a
  category label (e.g. "NEFT") as a person name.
- **PET 2 — Differential privacy**: aggregate COUNT and AVERAGE queries answered with calibrated
  Laplace noise, giving pure (ε, 0)-differential privacy. AVERAGE uses *public* bounds (clamping
  values into a declared plausible range) so sensitivity never depends on the real data's spread.
  A grouped breakdown (one aggregate per category, e.g. per `transaction_type`) costs **one** ε
  for the whole breakdown via parallel composition, not one ε per group. Every query spends from
  a shared per-user-per-dataset privacy budget (ε total = 5.0); once exhausted, further queries
  are refused. The UI shows a live budget meter, the mechanism/δ, and both the single-query and
  grouped-query tools side by side with the synthetic-data tool.

### Frontend
- Login, landing, institution-select, and signup screens (shared white-theme design across all
  three modes).
- One workspace page per mode, with the app routing each signed-in user to the mode matching
  their institution's domain.
- Dashboard split-view panels, decision badges, before/after previews, and (Mode 1) the access
  control matrix editor.

### Tests
- 60 automated backend tests (pytest): detection, the risk and policy engines, masking, sharing
  transforms, synthetic generation, differential privacy + budget, signup, and the Mode 1 admin
  access-control API.
- Frontend type-checks clean under `tsc -b` with `strict`, `noUnusedLocals`, `noUnusedParameters`.

## Intentionally descoped

These were part of the original design discussion (see `docs/05` and `docs/06`) and were
deliberately dropped for this build — not forgotten, not broken:

- **WebSockets / a live event feed.** No two-way realtime channel exists. Admin actions (e.g.
  editing the access matrix) are ordinary REST calls.
- **GitHub Actions / CI.** Tests are run locally (`pytest`, `tsc -b`), not on push.
- **k-anonymity.** Discussed early as a possible Mode 2 technique; not implemented. Mode 2's PETs
  are pseudonymisation, removal, and generalization (numeric banding) with a post-transform scan
  for leaked direct identifiers — a related but distinct approach from formal k-anonymity.
- **Hosting / a public URL.** The project is demoed locally.

## Pending / possible next steps

- A DPDP-alignment dashboard that aggregates and visualizes the audit log (the audit data itself
  is already captured for every mode).
- A retention-enforcement job (datasets already carry a `retention_expires_at`; nothing acts on
  it yet).
- Admin editing of risk rules themselves (currently the Mode 1 admin panel edits the role × field
  *permission* matrix; the underlying risk *rules* — which entity types map to which risk level —
  are seeded and DB-editable but have no dedicated admin UI yet).
- Per-person invite tokens or email-domain verification as a stronger alternative to the shared
  institution signup key.

## How to run

See the root `README.md` for full setup, including both ways to run the project:

- **Docker (recommended for running it on a new machine):** `docker compose up --build` builds
  and starts the backend, frontend, and an optional Redis container with no local Python/Node
  install needed. See `backend/Dockerfile`, `frontend/Dockerfile`, and the root
  `docker-compose.yml`.
- **Native:** create a venv, install backend dependencies with `uv`, seed the database, run
  `uvicorn`, then install and run the frontend dev server. Redis is optional either way — the app
  falls back to an in-process cache if it's unreachable.

## Demo access

All seeded demo accounts use the password `Demo@1234`. Institution signup keys are printed by the
seed script, e.g. Last Hope Hospital uses `LASTHOPE-HMS-2024`.
