#!/bin/sh
# Container entrypoint: make sure the database is reachable, seed it ONCE if it's empty, then
# start the API.
#
# Seeding is done with `--if-empty` (see app/db/seed/seed_all.py), which seeds only when the
# database has no data yet and otherwise leaves it completely untouched. That makes this safe to
# run on every start for both backends:
#   * SQLite on an ephemeral disk (e.g. a free host that wipes storage on restart): the file is
#     gone each cold start, so the database looks empty and gets reseeded -- the demo always works.
#   * PostgreSQL (persistent): the first deploy seeds it; every later restart finds existing data
#     and skips seeding, so patients, access-control edits, etc. are preserved across restarts.
set -e

# Wait for the database to accept connections. SQLite answers instantly; Postgres can take a
# few seconds to be reachable on a fresh deploy, so retry briefly before giving up.
python - <<'PY'
import time

from sqlalchemy import text

from app.db.base import engine

last_error = None
for attempt in range(1, 11):
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print(f"[entrypoint] Database reachable (attempt {attempt}).")
        break
    except Exception as exc:  # noqa: BLE001
        last_error = exc
        print(f"[entrypoint] Database not ready yet (attempt {attempt}/10): {exc}")
        time.sleep(2)
else:
    raise SystemExit(f"[entrypoint] Database unreachable after retries: {last_error}")
PY

echo "[entrypoint] Seeding demo data if the database is empty..."
python -m app.db.seed.seed_all --if-empty

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
