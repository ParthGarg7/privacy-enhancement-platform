<div align="center">

# 🔐 AI-Assisted Data Privacy Enhancement Platform

### Detect sensitive data, control who sees what, and share it safely — across three real-world privacy scenarios

*Hospital internal privacy · University privacy-preserving sharing · Banking synthetic data + differential privacy*

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=white)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)](https://typescriptlang.org)
[![Vite](https://img.shields.io/badge/Vite-8-646CFF?logo=vite&logoColor=white)](https://vite.dev)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://postgresql.org)
[![spaCy](https://img.shields.io/badge/spaCy-NER-09A3D5?logo=spacy&logoColor=white)](https://spacy.io)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docker.com)
[![Release](https://img.shields.io/badge/Release-v1.0.0-22c55e?logo=github&logoColor=white)](https://github.com/ParthGarg7/privacy-enhancement-platform/releases/tag/v1.0.0)
[![Live Demo](https://img.shields.io/badge/Live%20Demo-Vercel-000000?logo=vercel&logoColor=white)](https://privacy-enhancement-platform.vercel.app)

---

</div>

## 🌐 Live Demo

> **Deployed free, fully managed** — frontend on **Vercel** (global CDN) · backend on **Render** · PostgreSQL managed by **Render** · Redis on **Upstash** · automatic HTTPS everywhere.

### 🔗 **[privacy-enhancement-platform.vercel.app](https://privacy-enhancement-platform.vercel.app)**

| Service | URL |
|---------|-----|
| 🖥️ **App** | [privacy-enhancement-platform.vercel.app](https://privacy-enhancement-platform.vercel.app) |
| ⚡ **Backend API** | [/api/institutions](https://privacy-platform-backend.onrender.com/api/institutions?mode=hospital) |
| 📚 **API Docs (Swagger)** | [/docs](https://privacy-platform-backend.onrender.com/docs) |
| ❤️ **Health check** | [/api/health](https://privacy-platform-backend.onrender.com/api/health) |

> ⏳ The backend runs on Render's free tier, which sleeps after ~15 minutes idle. The first request after a quiet spell can take ~30–60s to wake it; it's fast once warm.

**Try it:** open the app, pick one of the three modes, and use a one-click demo login card on the sign-in screen (or the credentials in [Demo Credentials](#demo-credentials)). In Mode 1, log in as different hospital roles and watch the *same* patient record reveal, mask, or redact different fields per role.

---

## 🌟 What is this?

A platform that demonstrates **practical data-privacy techniques** end to end, built around three realistic institutional scenarios. Instead of one generic "anonymizer," it shows that privacy means different things in different contexts — and implements the right technique for each:

1. 🏥 **Mode 1 — Hospital / Internal Privacy Protection.** Automatically **detect** personal data in records, score its **risk**, and enforce **field-level, role-based access** so each staff role sees only what it should. A receptionist can add new patients; a doctor, nurse, billing admin, and the patient themselves each get a different, correctly masked view of the same record.
2. 🎓 **Mode 2 — University / Privacy-Preserving Sharing.** **Pseudonymise** identifying fields with a keyed HMAC so a dataset can be shared for analysis without exposing identities, compare the real vs. shared view side by side, and release a dataset to an email recipient.
3. 🏦 **Mode 3 — Banking / Synthetic Data + Differential Privacy.** Generate **synthetic** records that preserve the shape of real data without being real, and answer aggregate queries under **differential privacy** — calibrated random noise tracked against a privacy budget — so individual rows can't be reverse-engineered from the answers.

> Scope note: k-anonymity is intentionally **out of scope** — the project focuses on detection + RBAC, pseudonymisation, synthetic data, and differential privacy.

---

## 🤖 Understand This Project With AI

Don't feel like reading docs? **Copy the prompt below into ChatGPT, Claude, Gemini, or any AI assistant** — it turns your AI into a personal guide to this project, pitched at your level.

<details>
<summary><strong>📋 Click to expand the prompt, then copy it</strong></summary>

```text
You are now my personal guide to a software project called the "AI-Assisted Data Privacy
Enhancement Platform" (github.com/ParthGarg7/privacy-enhancement-platform). Read everything
below, then help me understand it.

FIRST, ask me: "Are you (a) new to tech, (b) a developer, or (c) somewhere in between?" Then
adapt every explanation to my answer. If I'm NEW, use everyday analogies and define every
technical word. If I'm a DEVELOPER, be precise and discuss trade-offs. If I'm IN BETWEEN, lead
with plain English then add the technical detail. Always invite follow-up questions, and if the
text below doesn't answer something, say so honestly instead of inventing details.

=== THE PROJECT ===
The platform demonstrates real data-privacy techniques across three institutional scenarios,
each a separate "mode" you log into:

MODE 1 - HOSPITAL (Internal Privacy Protection): The system scans each patient record, DETECTS
personal data (names, phone numbers, IDs, etc.) using both pattern matching (regex) and an NLP
model (spaCy named-entity recognition), and assigns each field a RISK level. Then it enforces
FIELD-LEVEL, ROLE-BASED ACCESS: the same record shows different things to a receptionist, nurse,
doctor, billing admin, hospital admin, or the patient - each field is either shown, masked, or
redacted based on that role's permissions and the field's risk. A receptionist can add new
patients, and the data persists in the database.

MODE 2 - UNIVERSITY (Privacy-Preserving Sharing): Identifying fields are PSEUDONYMISED using a
keyed HMAC (a one-way keyed hash), so a dataset can be shared for analysis without revealing who
is who. You can compare the real vs. pseudonymised view side by side and release a dataset to an
email recipient.

MODE 3 - BANKING (Synthetic Data + Differential Privacy): The system generates SYNTHETIC records
that look statistically like real data but describe no real person, and answers aggregate queries
under DIFFERENTIAL PRIVACY - it adds calibrated random noise and tracks a "privacy budget" so you
cannot reverse-engineer any individual's data from the answers.

=== TECH STACK ===
Backend: FastAPI (Python 3.11), SQLAlchemy 2, Pydantic 2. Auth is JWT (access + refresh tokens)
with Argon2id password hashing and role-based guards on every endpoint; new members register with
an institution signup key. PII detection uses spaCy + regex. Pseudonymisation uses a keyed HMAC
(cryptography lib). Synthetic data uses Faker. Data lives in PostgreSQL (SQLite in local dev);
Redis (optional) caches the JWT blacklist and the differential-privacy budget, and the app falls
back to an in-process cache if Redis is unavailable.
Frontend: React 18 + TypeScript, built with Vite 8, talking to the API via axios. Responsive for
phone, tablet, and laptop.
Packaging & deploy: Docker Compose runs the whole stack locally with one command. The live demo
is frontend on Vercel, backend + PostgreSQL on Render, Redis on Upstash - all free tiers.

Now: greet me, ask the level question above, and give me a one-paragraph summary of the project
matched to my answer.
```

</details>

---

## 🏗️ System Architecture

```mermaid
graph TB
    subgraph USER["👤 Users"]
        BROWSER["Browser — React SPA<br/>Mode 1 · Mode 2 · Mode 3"]
    end

    subgraph STACK["Backend (FastAPI)"]
        AUTH["Auth<br/>JWT + Argon2id · role guards"]
        DETECT["PII Detection<br/>regex + spaCy NER + risk scoring"]
        RBAC["Field-level RBAC<br/>allow · mask · redact"]
        PET["Privacy Techniques<br/>pseudonymisation · synthetic data · differential privacy"]
    end

    PG[("PostgreSQL<br/>users · orgs · datasets · records")]
    REDIS[("Redis / Upstash<br/>JWT blacklist · DP budget")]

    BROWSER --> AUTH
    AUTH --> DETECT
    AUTH --> RBAC
    AUTH --> PET
    DETECT --> PG
    RBAC --> PG
    PET --> PG
    AUTH --> REDIS
    PET --> REDIS
```

---

## 🧩 The Three Modes

| Mode | Scenario | Core privacy technique |
|------|----------|------------------------|
| 🏥 **Mode 1** | Last Hope Hospital — internal privacy | PII detection (regex + NER) + risk scoring + **field-level role-based masking** |
| 🎓 **Mode 2** | Central University — privacy-preserving sharing | **Pseudonymisation** (keyed HMAC) + side-by-side real/shared view + email release |
| 🏦 **Mode 3** | National Finance Bank — safe analytics | **Synthetic data** generation + **differential privacy** queries with a privacy budget |

### Mode 1 — how one field is decided

```mermaid
flowchart LR
    F["Raw field value"] --> D["Detect PII<br/>regex + spaCy NER"]
    D --> R["Assign risk level"]
    R --> P["Role policy +<br/>field permission"]
    P --> DEC{"Decision"}
    DEC -->|allow| SHOW["Show value"]
    DEC -->|mask| MASK["Masked value"]
    DEC -->|redact| RED["Redacted"]
```

---

## 🧑‍🤝‍🧑 Roles & Demo Credentials

Every endpoint is role-guarded. The sign-in screen offers one-click demo logins; you can also sign in manually with the credentials below (all share the password **`Demo@1234`**).

<a id="demo-credentials"></a>

| Mode | Role | Username |
|------|------|----------|
| 🏥 Hospital | Receptionist (adds new patients) | `receptionist` |
| 🏥 Hospital | Nurse | `nurse` |
| 🏥 Hospital | Doctor | `doctor` |
| 🏥 Hospital | Billing Admin | `billing_admin` |
| 🏥 Hospital | Hospital Admin | `hospital_admin` |
| 🏥 Hospital | Patient (sees only their own record) | `patient` |
| 🎓 University | Registrar | `registrar` |
| 🏦 Banking | Bank Data Officer | `bank_data_officer` |

**Institution signup keys** (needed to register a *new* member):

| Institution | Key |
|-------------|-----|
| Last Hope Hospital | `LASTHOPE-HMS-2024` |
| Central University | `UPES-REG-2024` |
| National Finance Bank | `NFB-SEC-2024` |

---

## 🚀 Quick Start

Two ways to run it: **Docker** (nothing to install but Docker) or **native** (faster edit-reload while developing).

### Option A — Docker

```bash
git clone https://github.com/ParthGarg7/privacy-enhancement-platform.git
cd privacy-enhancement-platform
cp .env.example .env          # defaults work as-is for a local demo
docker compose up --build
```

| Service | URL |
|---------|-----|
| 🖥️ **App** | http://localhost:8080 |
| ⚡ **Backend API** | http://localhost:8000 |
| 📚 **API Docs (Swagger)** | http://localhost:8000/docs |

The backend seeds the demo data automatically on first run and reuses it after that. Stop with `docker compose down` (add `-v` to wipe the volumes and start fresh).

### Option B — Native

```bash
# Backend
cd backend
uv venv && uv pip install -e ".[dev]"
python -m spacy download en_core_web_sm        # optional; regex-only without it
python -m app.db.seed.seed_all                 # seed demo data
uvicorn app.main:app --reload

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

Redis is optional in both setups — the app falls back to an in-process cache if it's unreachable.

---

## ☁️ Deploy for Free

The live demo runs entirely on free tiers: **Vercel** (frontend), **Render** (backend + managed PostgreSQL), **Upstash** (Redis). The backend is a one-click Render **Blueprint** ([`render.yaml`](render.yaml)) that provisions the web service *and* the database and wires `DATABASE_URL` automatically. Full step-by-step — accounts, env vars, seeding, keeping the backend warm — is in the **Deploying for free** section of the docs. Key points:

- **Data persists** on managed PostgreSQL; the database is seeded once when empty and never wiped on restart.
- **Keep it awake:** a free uptime monitor (e.g. UptimeRobot) pinging `/api/health` every 5 min keeps the backend from sleeping.
- ⚠️ Render's *free* PostgreSQL is deleted ~30 days after creation — fine for a time-boxed demo; upgrade or migrate for longer.

---

## 🔌 API Overview

Full interactive reference at **`/docs`** (Swagger). Main routers:

| Router | Prefix | Highlights |
|--------|--------|-----------|
| Auth | `/api/auth` | JWT register / login / refresh / me, Argon2id hashing, institution signup keys |
| Institutions | `/api/institutions` | Institutions per mode, roles |
| Datasets | `/api/datasets` | Datasets & records; **Mode 1** patient intake + field-level views |
| Sharing | `/api/sharing` | **Mode 2** pseudonymised sharing scenarios, preview, email release |
| Analytics | `/api/analytics` | **Mode 3** synthetic data + differential-privacy queries |
| Admin | `/api/admin` | Role × field permission matrix / access control |
| Meta | `/api/meta` | Demo-account helper (demo deployments only) |

---

## 🗄️ Data Storage

| Storage | Purpose | Lifetime |
|---------|---------|----------|
| **PostgreSQL** (SQLite in local dev) | Users, organizations, roles & permissions, datasets, records | Permanent |
| **Redis** (optional, Upstash) | JWT blacklist, differential-privacy budget | Ephemeral (in-process fallback) |

---

## 🛠️ Tech Stack

<table>
<tr><th>Layer</th><th>Technology</th></tr>
<tr><td><strong>Frontend</strong></td><td>React 18, TypeScript 5, Vite 8, axios, responsive CSS</td></tr>
<tr><td><strong>Backend</strong></td><td>FastAPI, Python 3.11, SQLAlchemy 2, Pydantic 2, Uvicorn</td></tr>
<tr><td><strong>PII detection</strong></td><td>spaCy (en_core_web_sm) + regex, risk scoring</td></tr>
<tr><td><strong>Privacy techniques</strong></td><td>Keyed-HMAC pseudonymisation (cryptography), synthetic data (Faker), differential privacy</td></tr>
<tr><td><strong>Databases</strong></td><td>PostgreSQL 15 (prod), SQLite (dev), Redis 7 (optional)</td></tr>
<tr><td><strong>Auth</strong></td><td>JWT (PyJWT) access + refresh, Argon2id (argon2-cffi / passlib), role-based guards</td></tr>
<tr><td><strong>DevOps</strong></td><td>Docker Compose, Vercel, Render (web + Postgres), Upstash</td></tr>
</table>

---

## 🧪 Testing

```bash
# Backend — 69 tests (auth, RBAC, detection, sharing, DP, patient intake)
cd backend && python -m pytest -q

# Frontend — strict type-check + production build
cd frontend && npx tsc -b && npm run build
```

---

## 🔒 Security Notes

- Passwords hashed with **Argon2id**; secrets (JWT key, pseudonymisation key) live only in `.env` / platform env vars, never in code.
- Every API endpoint is **role-guarded**; new members need a valid **institution signup key** to register.
- In production the demo-account helper endpoint is hidden by default (exposed on this public demo on purpose via an explicit opt-in).
- `.env` and database files are git-ignored and never committed.
