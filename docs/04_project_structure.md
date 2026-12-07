# Project Structure & Git Workflow

> **Status note (see `07_implementation_status.md`):** this document records the
> *design-phase* folder layout and doesn't match the shipped structure in a few places. The
> `alembic/` migrations scaffold described below was planned, then dropped — the project uses
> drop-all/create-all reseeding instead, so there are no migration files. Docker, on the other
> hand, *is* shipped, just laid out differently than planned here: instead of a `docker/` folder
> with separate dev/full compose files, each app owns one `Dockerfile` (`backend/Dockerfile`,
> `frontend/Dockerfile`) and a single `docker-compose.yml` lives at the repo root, alongside a
> root `.env.example` for it. See the root `README.md` for the Docker quick-start.

# Project Structure & Git Workflow

Single repository (not a GitHub org) - `ai-privacy-platform`. Monorepo: backend and frontend
live together so the whole team works from one place and one history.

## Folder Layout

```
ai-privacy-platform/
├── backend/
│   ├── app/
│   │   ├── api/                  # FastAPI routers, one file per resource
│   │   │   ├── auth.py
│   │   │   ├── users.py
│   │   │   ├── datasets.py
│   │   │   ├── detection.py
│   │   │   ├── risk.py
│   │   │   ├── policy.py
│   │   │   ├── transformation.py
│   │   │   ├── audit.py
│   │   │   └── admin.py
│   │   ├── core/
│   │   │   ├── config.py         # reads .env via pydantic-settings
│   │   │   ├── security.py       # JWT create/verify, password hashing
│   │   │   └── dependencies.py   # FastAPI Depends() for current_user, require_role, etc.
│   │   ├── db/
│   │   │   ├── base.py           # SQLAlchemy Base, session factory
│   │   │   ├── models/           # one file per table group
│   │   │   └── seed/             # seed_risk_rules.py, seed_role_policies.py, seed_demo_data.py
│   │   ├── services/
│   │   │   ├── pii_detection.py  # regex + spaCy NER
│   │   │   ├── risk_engine.py    # applies risk_rules to detections
│   │   │   ├── policy_engine.py  # role + purpose -> allow/mask/restrict/deny
│   │   │   ├── transformation.py # masking, pseudonymisation
│   │   │   ├── synthetic_data.py # Faker-based generation, preserves distributions
│   │   │   └── dp_engine.py      # differential privacy aggregate queries
│   │   ├── schemas/               # Pydantic request/response models
│   │   ├── websockets/
│   │   │   ├── connection_manager.py
│   │   │   └── events.py          # broadcasts security_events / job progress
│   │   └── main.py                # FastAPI app entrypoint
│   ├── tests/
│   │   ├── test_detection.py
│   │   ├── test_risk_engine.py
│   │   ├── test_policy_engine.py
│   │   └── test_rbac.py           # the "role X cannot fetch restricted field via direct API call" tests
│   ├── alembic/                    # migrations
│   ├── pyproject.toml              # uv-managed deps
│   ├── .env.example
│   └── Dockerfile
│
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   │   ├── Login.tsx
│   │   │   ├── Dashboard.tsx
│   │   │   ├── RecordView.tsx      # Mode 1
│   │   │   ├── SharingWorkflow.tsx # Mode 2
│   │   │   ├── SyntheticData.tsx   # Mode 3
│   │   │   └── Admin/
│   │   │       ├── RiskRules.tsx
│   │   │       ├── RolePolicies.tsx
│   │   │       └── AuditLog.tsx
│   │   ├── components/             # shared UI pieces (FieldChip, RiskBadge, MaskedValue...)
│   │   ├── api/                    # fetch/axios clients, one per backend resource
│   │   ├── context/                # AuthContext (JWT), WebSocketContext
│   │   ├── hooks/
│   │   └── App.tsx
│   ├── package.json
│   ├── vite.config.ts
│   ├── .env.example
│   └── Dockerfile
│
├── docker/
│   ├── docker-compose.dev.yml      # Redis + Postgres ONLY - used during daily development
│   └── docker-compose.full.yml     # everything containerized - CI / deployment
│
├── docs/                           # this folder - all planning docs
│   ├── 01_scenarios_and_dpdp.md
│   ├── 02_database_schema.md
│   ├── 03_risk_rules_engine.md
│   ├── 04_project_structure.md
│   ├── 05_auth_websockets_secrets.md
│   └── 06_tech_stack_and_admin_decisions.md
│
├── .github/
│   └── workflows/                  # GitHub Actions - added at CI/CD stage
│
├── .gitignore
├── .env.example                    # top-level, if any shared vars
└── README.md
```

## Why monorepo (not multiple repos)
One repo = one issue tracker, one PR history, one place for teammates to clone. Since it's a
college project with a small team, splitting into multiple repos only adds overhead (version
mismatches between frontend/backend, multiple CI configs). Monorepo keeps it simple.

## Branching Convention

- `main` - protected. Always deployable/demoable. No direct pushes.
- `dev` - integration branch. Feature branches merge here first; `main` gets updated from `dev`
  at milestones (e.g. before a demo/submission).
- Feature branches: `feature/<module-name>`, e.g. `feature/auth`, `feature/pii-detection`,
  `feature/mode1-ui`, `feature/risk-engine`.
- Fix branches: `fix/<short-description>`.
- Every feature branch → Pull Request into `dev` → at least one other teammate reviews/approves
  → merge. Even solo, open the PR anyway - it's a clean record of what changed and why, and
  matches how real teams work (useful to mention in your report).

## Team Split Suggestion (adjust to your actual team)

| Area | Owns |
|---|---|
| Backend core (auth, DB, models) | 1 person |
| Detection + risk/policy engine | 1 person |
| Transformation services (masking, synthetic, DP) | 1 person |
| Frontend (pages, components) | 1–2 people |
| Docker/DevOps/CI | 1 person (can overlap with backend owner) |

Each module lives in its own folder (see layout above) specifically so two people editing
different modules rarely touch the same file - reduces merge conflicts.

## .gitignore essentials (critical - prevents secrets/junk from reaching GitHub)
```
.env
.env.local
__pycache__/
*.pyc
.venv/
node_modules/
dist/
build/
*.db
*.sqlite3
.DS_Store
```
