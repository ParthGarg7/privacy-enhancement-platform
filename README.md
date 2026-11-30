# AI-Assisted Data Privacy Enhancement Platform

A web-based platform that detects personally identifiable information (PII), classifies privacy
risk, enforces role- and purpose-based access control (RBAC), and applies privacy-enhancing
transformations. It demonstrates engineering practices aligned with India's Digital Personal Data
Protection Act, 2023 (DPDP) — it does **not** claim legal compliance.

> Academic major project — School of Computer Science, University of Petroleum & Energy Studies.

## The three modes

| Mode | Demo domain | What it does |
|------|-------------|--------------|
| **1. Internal Privacy Protection** | Hospital | Shows a record with fields masked/restricted per the viewer's role + purpose |
| **2. Privacy-Preserving Sharing** | University | Produces a transformed "release candidate" dataset safe to share externally |
| **3. Privacy-Preserving AI/Analytics** | Banking | Generates synthetic data for model training; optional differential-privacy aggregates |

The same engine runs all three — domain differences are **data** (seed rules, roles, records),
not code.

## Tech stack

- **Backend:** FastAPI (Python 3.10+), SQLAlchemy, Alembic
- **Database:** SQLite (dev) → PostgreSQL (prod); Redis for cache / sessions / live events
- **Detection:** regex + spaCy NER
- **Auth:** JWT (access + refresh), Argon2id password hashing
- **Realtime:** WebSocket (audit feed, job progress)
- **Frontend:** React + Vite
- **Containers:** Docker (dev: Postgres+Redis only; full compose for CI/deploy)

## Repository layout

```
backend/    FastAPI app, services, models, tests
frontend/   React + Vite app
docker/     docker-compose.dev.yml (infra) and docker-compose.full.yml (everything)
docs/       Design docs — scenarios, schema, risk rules, auth, decisions
```

See [`docs/`](docs/) for the full design: scenarios & DPDP mapping, database schema, the risk-rules
engine, project structure, auth/WebSocket/secrets, and tech-stack decisions.

## Quick start (development)

> Full setup instructions will expand as modules land. Baseline below.

### 1. Infrastructure (Postgres + Redis) — optional for SQLite-only dev
```bash
docker compose -f docker/docker-compose.dev.yml up -d
```

### 2. Backend
```bash
cd backend
cp .env.example .env          # then fill in real values
uv sync                       # install dependencies
uv run python -m app.db.seed.seed_all   # create tables + seed demo data
uv run uvicorn app.main:app --reload
```
API docs: http://localhost:8000/docs

### 3. Frontend
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```
App: http://localhost:5173

### Optional: spaCy NER model
Regex detection works out of the box. To enable name/org/location NER:
```bash
cd backend
uv run python -m spacy download en_core_web_sm
```
If the model is absent, detection falls back to regex only (the app still runs).

## Security notes

- Secrets live in `.env` (git-ignored); only `.env.example` is committed.
- Passwords hashed with Argon2id — never stored or logged in plaintext.
- RBAC is enforced **server-side** on every protected operation.
- No raw PII is written to logs or audit events.
- All demonstration data is **synthetic**.
