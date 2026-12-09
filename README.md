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

Not used in this build (see `docs/07_implementation_status.md` for why): GitHub Actions/CI,
WebSockets, k-anonymity.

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

There are two ways to run this: Docker (no Python/Node install needed, works the same on any
machine) or natively (faster edit-reload loop while developing). Pick one.

### Option A: Docker

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) (includes Docker
Compose), then from the repo root:

```bash
cp .env.example .env     # defaults work as-is for a local demo; edit if you want your own secrets
docker compose up --build
```

That one command builds the backend image (FastAPI + all Python deps + the spaCy model), the
frontend image (the production Vite build, served by nginx), and starts an optional Redis
container alongside them — see `docker-compose.yml`. On first start the backend automatically
seeds the demo data (same accounts and signup keys as below); later starts reuse the same data
since it's on a persistent volume, and don't re-seed.

- App: http://localhost:8080
- API docs: http://localhost:8000/docs
- API: http://localhost:8000/api

To stop everything: `docker compose down` (add `-v` to also delete the SQLite/output volumes and
start fresh next time). To rebuild after changing code: `docker compose up --build` again.

If port 8080 or 8000 is already taken on your machine, change the left-hand side of the `ports:`
mapping for that service in `docker-compose.yml` (e.g. `"8081:80"`).

### Option B: Run natively

#### 1. Backend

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

#### 2. Frontend (separate terminal)

```bash
cd frontend
npm install
npm run dev
```
App: http://localhost:5173

#### 3. Log in

Open the app, pick a mode, pick the institution, then either:
- click a **demo access** card to fill the login form with seeded credentials, then press **Sign
  in** (there's no auto-login), or
- sign up yourself using the institution's signup key (printed by the seed script; see below).

#### Optional: spaCy NER model

(Docker already includes this — nothing to do there.) Regex detection works out of the box with
zero setup. To additionally enable name/organization/location detection via NER when running
natively:
```bash
cd backend
python -m spacy download en_core_web_sm
```
If the model isn't installed, detection silently falls back to regex-only — nothing breaks.

#### Redis is optional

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
69 tests should pass. For the frontend, a type-check is the closest equivalent to a test suite:
```bash
cd frontend
npx tsc -b
```

## Deploying for free

Three free-tier services cover the whole stack: Render for the backend, Vercel for the frontend,
Upstash for Redis. None of this is required to demo the project locally — it's for a public URL.

### Backend → Render

1. Push this repo to GitHub, then on [Render](https://render.com): **New +** → **Blueprint** →
   connect the repo. Render reads the root `render.yaml` and creates **two** resources
   automatically: the backend web service (from `backend/Dockerfile`) and a managed **PostgreSQL**
   database, with `DATABASE_URL` wired from the database into the service.
2. Render will prompt for the two env vars marked `sync: false` in `render.yaml`: `REDIS_URL`
   (paste your Upstash connection string below, or leave blank to run without Redis) and
   `CORS_ORIGINS` (your Vercel URL, once you have it — step 2 below; you can leave this blank
   initially and fill it in after deploying the frontend, then redeploy).
3. **Data persistence:** the app uses that managed Postgres, so your data survives restarts and
   redeploys (the free web service's own disk is ephemeral, but the database is separate). The
   database is **seeded once** on first deploy and never wiped afterwards — on every later restart
   the entrypoint sees existing data and skips seeding (see `backend/docker-entrypoint.sh` and
   `seed_all.seed_if_empty`). ⚠️ Render's *free* Postgres is deleted ~30 days after creation — fine
   for a time-boxed demo; for longer, upgrade the database or point `DATABASE_URL` at another free
   Postgres (Neon/Supabase). Prefer the zero-infra SQLite build instead? Set `DATABASE_URL` to
   `sqlite:////app/data/privacy_platform.db` and delete the `databases:` block in `render.yaml`
   (note: that data then resets whenever the free instance restarts).
4. **Seeding in production:** the seed script refuses to run when `ENVIRONMENT=production` so it can
   never wipe a real database. `render.yaml` sets `ALLOW_PRODUCTION_SEED=true` to allow the
   one-time first-deploy seed; it's only ever destructive on an already-empty database, so it's
   safe to leave on. Set it to false if you pre-load the database some other way.
5. **One-click demo logins in production:** the `/api/meta/demo-accounts` endpoint (which powers
   the quick-login cards on the sign-in screen) is hidden outside development by default, so a real
   app never advertises account names and passwords. Since this is a public demo with synthetic
   accounts and a documented password, `render.yaml` sets `EXPOSE_DEMO_ACCOUNTS=true` to show them.
   Remove it for a deployment with real users.
6. **Faster cold starts:** the spaCy NLP model loads lazily (on first PII detection) instead of at
   startup, so the service comes up quickly after a free-tier spin-down. The first record view then
   pays the one-time model-load cost. Set `WARM_SPACY_ON_STARTUP=true` to warm it at boot instead.

### Frontend → Vercel

1. On [Vercel](https://vercel.com): **Add New** → **Project** → import the repo, set **Root
   Directory** to `frontend`. Vercel picks up `frontend/vercel.json` automatically.
2. Add one environment variable in the Vercel project settings: `VITE_API_BASE_URL` = your
   Render backend's URL (e.g. `https://privacy-platform-backend.onrender.com`, no trailing slash,
   no `/api` — the app already adds that). This is the one thing that's different from the Docker
   setup, where the frontend and backend share an origin and no base URL is needed at all (see
   `frontend/src/api/client.ts`).
3. Deploy. Then go back to Render and set `CORS_ORIGINS` to this Vercel URL so the backend
   accepts requests from it, and redeploy the backend.

### Redis → Upstash

1. On [Upstash](https://upstash.com): create a free Redis database, copy its `rediss://...`
   connection string.
2. Paste it as `REDIS_URL` in the Render dashboard (step 2 above) and redeploy. No code changes —
   the app already reads `REDIS_URL` from the environment either way. Skip this entirely if you'd
   rather run without Redis; the JWT blacklist and Mode 3 privacy-budget cache both fall back to
   an in-process equivalent automatically.

## Security notes

- Secrets live in `.env` (git-ignored); only `.env.example` is committed.
- Passwords are hashed with Argon2id — never stored or logged in plaintext.
- RBAC is enforced **server-side** on every protected route, never trusting the frontend to hide
  a button.
- No raw PII is ever written to the audit log — only safe, aggregate metadata (e.g. "5 shown, 3
  masked, 4 restricted").
- All demonstration data is **synthetic**, generated by the seed script.
