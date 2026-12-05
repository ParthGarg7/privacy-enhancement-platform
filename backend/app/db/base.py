"""
Database foundation: the SQLAlchemy engine, session factory, and declarative Base.

One set of models works against both SQLite (development) and PostgreSQL (production) —
only DATABASE_URL changes. SQLite needs a special connect arg to allow use across threads
(FastAPI's default threadpool), which we add conditionally.
"""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings

# SQLite requires check_same_thread=False when used with FastAPI's threadpool.
# For PostgreSQL this arg must NOT be passed.
_connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    _connect_args = {"check_same_thread": False}

# echo=True in debug prints SQL to the console — handy while learning/building.
engine = create_engine(
    settings.DATABASE_URL,
    connect_args=_connect_args,
    echo=settings.SQL_ECHO,  # off by default; turn on only to debug SQL (it's slow + noisy)
    future=True,
)

# Session factory. Each request gets its own session via the get_db() dependency.
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    """Declarative base all ORM models inherit from."""
    pass


def get_db():
    """
    FastAPI dependency that yields a database session and guarantees it is closed,
    even if the request handler raises. Usage:

        @router.get("/x")
        def handler(db: Session = Depends(get_db)):
            ...
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
