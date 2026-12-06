> **Status note (see `07_implementation_status.md`):** this records the stack decisions made
> during planning. Two were later reconsidered and intentionally descoped for the final build:
> **Docker/docker-compose** (the project runs natively — SQLite + optional Redis, no containers)
> and **GitHub Actions CI/CD**. Redis is used, but only as an optional, fail-fast cache (JWT
> blacklist, DP budget); the app works fully without it. The Admin Panel section below describes
> the *intended* scope (risk-rule editing, user management, a filterable audit viewer); what was
> actually built is the Mode 1 role x field access-control matrix (Hospital Admin only) — see the
> status doc for the precise, current feature list.

---

# Tech Stack Summary & Admin Panel Decision

## Final Stack

| Layer | Choice | Notes |
|---|---|---|
| Backend | FastAPI (Python) | async, auto docs (OpenAPI), good fit for a service-oriented engine |
| Backend package manager | uv | faster than pip/venv, drop-in replacement |
| Frontend | React + Vite | component-based, fast dev server; Node.js is only the build tool underneath, not a separate server we write |
| Primary DB | SQLite (dev) → PostgreSQL (prod/heavy) | same SQLAlchemy models, swap connection string only |
| Cache / live layer | Redis | sessions, JWT blacklist, rate limiting, cached detections, pub/sub for WebSocket events |
| Detection | regex + spaCy NER | per SRS §2.1, §2.6 |
| Password hashing | Argon2id / bcrypt | per SRS §4.2 |
| Realtime | WebSocket (not SSE) | two-way needed - see `05_auth_websockets_secrets.md` |
| Containerization | Docker - split dev/prod (see below) | |
| CI/CD | GitHub Actions | added at the end, once core features exist |
| Hosting (end of project) | Caddy (auto-HTTPS) + a free-tier host (Render/Railway/Fly.io) or Cloudflare Tunnel | decided at deployment stage |
| Repo | Single GitHub repo, not an org | `ai-privacy-platform` |

## Docker - the dev/prod split (recap + reasoning)

**During development:**
- Run natively (no container): FastAPI backend (via `uv run`), so you get instant reload without
  Docker's RAM/startup overhead
- Run in Docker: PostgreSQL + Redis (via `docker/docker-compose.dev.yml`) - these are the pieces
  not installed on your machine, and you don't want to install them natively just for this
  project
- React + Vite dev server: run natively too (`npm run dev`) for instant hot-reload - same
  reasoning as the backend. (Earlier we considered containerizing this for dev, but since it's a
  dev server you restart constantly, native is faster and lighter; it still gets containerized
  for the final full-stack image.)
- You can stay on plain SQLite with **zero containers** for quick everyday coding, and only spin
  up the Postgres+Redis containers when testing the "heavy load" path specifically.

**At the end (CI/CD + deployment):**
- `docker/docker-compose.full.yml` containerizes everything - backend, frontend (served as a
  static build or via its own small server), PostgreSQL, Redis - because "runs anywhere"
  matters once GitHub Actions or a hosting provider is involved, and that's exactly where
  Docker's benefits (reproducibility, no "works on my machine") pay off.

## Admin Panel - Decision & Reasoning

**Recommendation: Yes to an admin panel with editing power over rules/policies. No to raw
database or SQL access from the frontend, ever.**

### What the Admin panel SHOULD do
- Edit `risk_rules` rows (add/disable/change risk level or action for a field/entity type)
- Edit `role_policies` / `role_field_permissions` (change what a role can see, per purpose)
- Manage users and role assignments
- View the `security_events` audit log, filter by user/action/date
- View the DPDP compliance dashboard (see `01_scenarios_and_dpdp.md`)
- Configure `retention_policies`

Every one of these goes through a **validated API endpoint** (Pydantic schema validation,
role-checked - only Admin role can call `/admin/*` routes) and **every change gets written to
`security_events`** just like any other action in the system.

### What the Admin panel should NEVER do
- Expose a raw SQL console or "run any query" feature
- Allow editing a table's rows directly without going through the matching service/validation
  layer
- Allow deleting audit log entries (security_events should be append-only - even Admin can't
  edit history, only act going forward)

### Why this matters specifically for this project
The entire pitch of the platform is: *"access and changes go through validation and get
logged."* A raw database editor in the admin panel would be a backdoor around the exact thing
the project is built to demonstrate - it bypasses the risk engine, the policy engine, and the
audit trail all at once. Beyond the security risk (SQL injection surface, no field-level
checks), it would undercut your own argument in front of evaluators: "we built an access-control
system, except the admin can skip all of it" is a contradiction you don't want to defend.

Scoped admin editing (rules/policies/users via controlled forms) gives you all the real
flexibility you need - and if a rule needs tweaking during the demo, that happens live through
the UI, which is actually a better demo moment than editing a config file.
