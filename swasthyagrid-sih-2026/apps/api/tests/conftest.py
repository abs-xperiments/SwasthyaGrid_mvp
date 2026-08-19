"""Test fixtures.

Tests run against a real PostgreSQL database, because the capacity, optimisation
and audit behaviour we care about is inseparable from the schema. They do NOT run
against the *demo* data: everything here lives in a dedicated `swasthyagrid_test`
schema, so a test run can never clear the dataset the application is serving.

The application's own engine (public schema) is left untouched, and the FastAPI
`get_db` dependency is overridden for the whole session so API tests hit the test
schema too.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.db import get_db, make_engine
from app.main import app
from app.models import Base
from app.seed.generator import seed_district

TEST_SCHEMA = "swasthyagrid_test"


@pytest.fixture(scope="session")
def test_engine():
    # Every statement renders as `swasthyagrid_test.<table>`; see make_engine() for
    # why search_path cannot be trusted on Neon's pooled endpoint.
    engine = make_engine(schema=TEST_SCHEMA)
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {TEST_SCHEMA}"))
    # Tables are built from the same metadata Alembic autogenerates from;
    # `test_migrations_match_models` separately asserts the migration head has not
    # drifted from that metadata.
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def test_sessionmaker(test_engine):
    return sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


@pytest.fixture(scope="session", autouse=True)
def _use_test_schema_for_api(test_sessionmaker):
    """Point every API request at the test schema for the duration of the session."""

    def _get_db() -> Iterator[Session]:
        db = test_sessionmaker()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _get_db
    yield
    app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def seeded_db(test_sessionmaker) -> Iterator[Session]:
    """Seed the demo district into the test schema once, then share the session."""
    db = test_sessionmaker()
    try:
        seed_district(db)
        db.commit()
        yield db
    finally:
        db.rollback()
        db.close()
