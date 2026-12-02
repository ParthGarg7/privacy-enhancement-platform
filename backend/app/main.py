"""
FastAPI application entrypoint.

Wires up CORS (so the React dev server can call the API), a health check, and the routers
that exist so far. More routers (datasets, detection, the three modes, admin, websockets)
are added as those modules land.
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import analytics, auth, datasets, institutions, meta, sharing
from app.core.config import settings

app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    description="AI-assisted data privacy enhancement platform (PII detection, RBAC, PETs).",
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


@app.get("/api/health", tags=["health"])
def health() -> dict:
    """Simple liveness check used by the frontend and by container healthchecks."""
    return {"status": "ok", "app": settings.APP_NAME, "environment": settings.ENVIRONMENT}
