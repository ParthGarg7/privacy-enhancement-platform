"""
FastAPI application entrypoint.

Wires up CORS (so the React dev server can call the API), a health check, and the routers
that exist so far. More routers (datasets, detection, the three modes, admin, websockets)
are added as those modules land.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, analytics, auth, datasets, institutions, meta, sharing
from app.core.config import settings
from app.services.pii_detection import warm as warm_detection


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Warm the spaCy model at startup so the first Mode 1 record view isn't delayed by the
    # one-time model load. Safe no-op if spaCy/model isn't installed (regex-only fallback).
    try:
        warm_detection()
    except Exception:
        pass
    yield

app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    description="AI-assisted data privacy enhancement platform (PII detection, RBAC, PETs).",
    lifespan=lifespan,
)

# Allow the frontend origin(s) to call the API during development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers.
app.include_router(auth.router)
app.include_router(institutions.router)
app.include_router(datasets.router)
app.include_router(meta.router)
app.include_router(sharing.router)
app.include_router(analytics.router)
app.include_router(admin.router)


@app.get("/api/health", tags=["health"])
def health() -> dict:
    """Simple liveness check used by the frontend and by container healthchecks."""
    return {"status": "ok", "app": settings.APP_NAME, "environment": settings.ENVIRONMENT}
