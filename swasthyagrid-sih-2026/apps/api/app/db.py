"""Database engine and session management."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

_settings = get_settings()


def make_engine(url: str | None = None, schema: str = "public") -> Engine:
    """Build an engine whose SQL always names `schema` explicitly.

    Every statement is rendered as `<schema>.<table>` via schema_translate_map,
    rather than relying on the connection's search_path.

    This is not a stylistic choice. Neon's pooled endpoint (`-pooler`) does not
    reliably reset session state between clients, so a `SET search_path` issued by
    one connection can be inherited by an unrelated one and silently redirect writes
    to the wrong schema. Naming the schema in the SQL itself is immune to that, and
    it is what lets the test suite use its own schema safely.
    """
    # Neon pools connections server-side; pre_ping avoids handing out a stale socket
    # after the free-tier compute has auto-suspended.
    return create_engine(
        url or _settings.database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        pool_recycle=300,
    ).execution_options(schema_translate_map={None: schema})


engine = make_engine()

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a request-scoped session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Transactional scope for scripts and background work."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
