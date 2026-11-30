# Backend image — used by docker-compose.full.yml for CI/deploy.
FROM python:3.11-slim

# Avoid interactive prompts; keep Python output unbuffered for logs.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System deps needed by psycopg2 / argon2 build (slim image is minimal).
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install uv (fast installer) and use it to resolve dependencies.
RUN pip install uv

# Copy dependency manifest first for better layer caching.
COPY pyproject.toml ./
RUN uv pip install --system -r <(uv pip compile pyproject.toml 2>/dev/null) || uv pip install --system fastapi "uvicorn[standard]" sqlalchemy alembic psycopg2-binary redis pyjwt "passlib[argon2]" argon2-cffi spacy faker pandas pydantic pydantic-settings python-multipart email-validator

# Copy the application source.
COPY . .

EXPOSE 8000

# Production entrypoint (no --reload).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
