"""Guards on the schema itself.

The test suite builds its tables from `Base.metadata` rather than by running the
migrations, so the risk this file covers is drift: a model changed, but nobody
generated the migration to match. That would pass every other test and then fail
on a fresh deployment.
"""

from __future__ import annotations

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from app.db import engine
from app.models import Base


def test_migrations_match_models():
    """The migrated database (public schema) must match the ORM metadata exactly."""
    with engine.connect() as conn:
        context = MigrationContext.configure(conn)
        diff = compare_metadata(context, Base.metadata)

    assert diff == [], (
        "The migrated schema has drifted from the models. Generate a migration:\n"
        "  cd apps/api && uv run alembic revision --autogenerate -m '<what changed>'\n"
        f"Detected differences: {diff}"
    )


def test_tests_write_only_to_their_own_schema(seeded_db):
    """The isolation itself: seeded rows must land in the test schema, not the demo one.

    Asserted by counting through fully-qualified schema names, so this fails loudly
    if the mapping is ever lost.
    """
    from sqlalchemy import text

    in_test = seeded_db.execute(text("select count(*) from swasthyagrid_test.hospitals")).scalar()
    assert in_test == 5, "seeded hospitals should be in the test schema"
