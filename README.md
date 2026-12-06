# AI-Assisted Data Privacy Enhancement Platform

A web-based platform that detects personally identifiable information (PII), classifies privacy
risk, enforces role- and purpose-based access control (RBAC), and applies privacy-enhancing
technologies (PETs). It demonstrates engineering practices aligned with India's Digital Personal
Data Protection Act, 2023 (DPDP) — it does **not** claim legal compliance.

> Academic major project.

## The three modes

One shared engine (detect PII → classify risk → policy decision → transform → validate → audit)
powers three demos, each on its own domain:

| Mode | Demo institution | What it shows |
|------|-------------------|---------------|
| **1 — Internal Privacy Protection** | Last Hope Hospital | The same patient record, masked differently per viewer role and purpose. An admin panel lets the Hospital Admin edit exactly what each role sees, live. |
| **2 — Privacy-Preserving Sharing** | Central University | Turning a raw student dataset into a safe "release candidate" for an external recipient (pseudonymise / remove / generalize), with a live before/after split view. |
| **3 — Privacy-Preserving AI/Analytics** | National Finance Bank | Two PETs: synthetic data generation (for model training) and differential-privacy aggregate queries (single + grouped) against a shared privacy budget. |

Domain differences are **data** (seeded roles, rules, records) — the detection, risk, and policy
engines are the same code for all three.

## Architecture

```
Browser (React + Vite)
        │  REST (JWT bearer)
        ▼
FastAPI backend
  ├─ auth           — signup/login/refresh/logout, Argon2id, JWT access+refresh
  ├─ institutions   — public onboarding data (no auth)
  ├─ datasets       — Mode 1: dataset/record listing + the role-aware record view
  ├─ sharing        — Mode 2: scenarios, preview, release jobs
  ├─ analytics      — Mode 3: synthetic data jobs, DP query, DP grouped query
  ├─ admin          — Mode 1: role × field access-control matrix (Hospital Admin only)
  └─ services       — pii_detection, risk_engine, policy_engine, transformation,
                       synthetic_data, dp_engine, audit  (shared across all three modes)
        │
        ▼
SQLite (dev) ── optional Redis (JWT blacklist + Mode 3 privacy-budget cache; the app runs
                 fully without it — see "Redis is optional" below)
```

## Tech stack

- **Backend:** FastAPI (Python ≥3.10), SQLAlchemy 2.0, Pydantic v2, uv for dependency management
- **Database:** SQLite by default (zero setup); the same models work against PostgreSQL by
  changing one connection string, with Alembic configured for migrations
- **Detection:** regex detectors (email, phone, Aadhaar, PAN, account number) + optional spaCy
  NER; falls back to regex-only if the model isn't installed
- **Auth:** JWT (access + refresh), Argon2id password hashing
- **Frontend:** React + TypeScript (strict) + Vite
- **Tests:** pytest (backend, 60 tests), `tsc -b` strict type-checking (frontend)

Not used in this build (see `docs/07_implementation_status.md` for why): Docker, GitHub
Actions/CI, WebSockets, k-anonymity.

## Repository layout

```
backend/    FastAPI app (app/api, app/services, app/db/models, app/db/seed), tests/
frontend/   React + Vite app (src/pages, src/components, src/api, src/context)
docs/       Design docs — scenarios & DPDP mapping, schema, risk-rules engine, project
            structure, auth design, tech-stack decisions, and the current implementation status
```

See [`docs/07_implementation_status.md`](docs/07_implementation_status.md) for the authoritative,
up-to-date list of what's built, what was intentionally descoped, and what's left.

## Quick start

### 1. Backend

```bash
cd backend
uv venv
.venv\Scripts\Activate.ps1          # Windows PowerShell — use .venv\Scripts\activate.bat for cmd,
                                     # or `source .venv/bin/activate` on macOS/Linux
uv pip install -e .

cp .env.example .env                # defaults work as-is for local dev; edit if you want your own secrets

python -m app.db.seed.seed_all      # creates tables + seeds demo data (drops and recreates them —
                                     # safe to re-run any time you want a clean demo state)
python -m uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs — API: http://localhost:8000/api

> Keep this terminal open and **activate the venv every time** before running backend commands —
> otherwise packages resolve from your global Python instead of the project's isolated one.

### 2. Frontend (separate terminal)

```bash
cd frontend
npm install
npm run dev
```
App: http://localhost:5173

### 3. Log in

Open the app, pick a mode, pick the institution, then either:
- click a **demo access** card to fill the login form with seeded credentials, then press **Sign
  in** (there's no auto-login), or
- sign up yourself using the institution's signup key (printed by the seed script; see below).

### Optional: spaCy NER model

Regex detection works out of the box with zero setup. To additionally enable name/organization/
location detection via NER:
```bash
cd backend
python -m spacy download en_core_web_sm
```
If the model isn't installed, detection silently falls back to regex-only — nothing breaks.

### Redis is optional

The app is built to run **fully without Redis**: the JWT blacklist and the Mode 3 privacy-budget
cache both fall back to an in-process equivalent when Redis isn't reachable. The client uses a
short connect timeout and backs off for 15 seconds after a failed connection attempt, so a
missing Redis costs at most one slightly-slower request — never a delay on every request. If you
do want real Redis (e.g. to test multi-process budget sharing), set `REDIS_URL` in `.env` and
start a local Redis server; no code changes needed either way.

## Demo accounts

Every seeded account uses the password **`Demo@1234`**. The seed script prints the full list
(domain, username, role) and each institution's signup key when it runs, for example:

| Institution | Signup key |
|---|---|
| Last Hope Hospital | `LASTHOPE-HMS-2024` |
| Central University | `UPES-REG-2024` |
| National Finance Bank | `NFB-SEC-2024` |

Hospital roles: Receptionist, Nurse, Doctor, Billing Admin, Hospital Admin.
University: Registrar (no self-signup — provisioned only).
Banking: Bank Data Officer.

## Running the tests

```bash
cd backend
.venv\Scripts\Activate.ps1
python -m pytest -q
```
60 tests should pass. For the frontend, a type-check is the closest equivalent to a test suite:
```bash
cd frontend
npx tsc -b
```

## Security notes

- Secrets live in `.env` (git-ignored); only `.env.example` is committed.
- Passwords are hashed with Argon2id — never stored or logged in plaintext.
- RBAC is enforced **server-side** on every protected route, never trusting the frontend to hide
  a button.
- No raw PII is ever written to the audit log — only safe, aggregate metadata (e.g. "5 shown, 3
  masked, 4 restricted").
- All demonstration data is **synthetic**, generated by the seed script.
