#!/bin/sh
# Container entrypoint: seed the database on first run only, then start the API.
#
# Seeding DROPS and recreates all tables (see app/db/seed/seed_all.py), so it must never run
# against a database that already has data. We only auto-seed when the configured SQLite file
# doesn't exist yet (first start against a fresh volume). On every later start — the normal
# case with a persistent volume — the file is already there, so we skip straight to uvicorn and
# existing data (patients, access-control edits, etc.) is left untouched.
#
# For a non-SQLite DATABASE_URL (e.g. Postgres in a heavier deployment) this always skips
# auto-seed; run `docker compose exec backend python -m app.db.seed.seed_all` manually once.
set -e

DB_FILE=$(python - <<'PY'
import re
from app.core.config import settings

m = re.match(r"sqlite:///(.+)$", settings.DATABASE_URL)
print(m.group(1) if m else "")
PY
)

if [ -n "$DB_FILE" ] && [ ! -f "$DB_FILE" ]; then
    echo "[entrypoint] No existing database at $DB_FILE — seeding demo data..."
    python -m app.db.seed.seed_all
else
    echo "[entrypoint] Existing database (or non-SQLite backend) found — skipping auto-seed."
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
