"""Shared pytest setup.

Two rules protect real data:

1. Tests that need no database never connect to one.
2. Tests marked ``db`` run only when POSTGRES_DB ends in ``_test``, the host is
   this machine, and CYBERRANGE_ALLOW_DESTRUCTIVE_TESTS=1 is set. They delete
   every row in the tables they use, so they must never be pointed at a
   development or production database. See safeguards.py for the rule.
"""

import os

import pytest
from pydantic import ValidationError

try:
    import app.core.config  # noqa: F401  (builds Settings from env / .env)
except ValidationError:
    # No real configuration is available (for example in CI). Use throwaway
    # values so the app can be imported; no database is contacted by default.
    os.environ.setdefault("POSTGRES_PASSWORD", "test-only-placeholder")
    os.environ.setdefault("JWT_SECRET_KEY", "test-only-jwt-secret-not-for-real-use")
    import app.core.config  # noqa: F401

from app.core.config import settings  # noqa: E402
from safeguards import (  # noqa: E402
    OPT_IN_VARIABLE,
    CleanupIncomplete,
    RefusedToEmptyDatabase,
    cleaned_database,
    destructive_tests_blocked_reason,
    project_migration_heads,
)


@pytest.fixture(scope="session")
def test_database_ready():
    """Skip db tests unless every safeguard in safeguards.py is satisfied."""
    reason = destructive_tests_blocked_reason(
        settings.POSTGRES_DB,
        settings.POSTGRES_HOST,
        os.environ.get(OPT_IN_VARIABLE),
    )

    if reason:
        pytest.skip(reason)

    return True


@pytest.fixture
def clean_db(test_database_ready):
    """Give the test an empty, migrated test database, and empty it afterwards.

    Both cleanups run through ``cleaned_database``: the same guarded procedure
    before and after, each followed by a check that every table is empty.
    """
    from app.db.base import Base
    from app.db.session import engine

    try:
        with cleaned_database(
            engine, list(Base.metadata.tables), project_migration_heads()
        ):
            yield
    except (RefusedToEmptyDatabase, CleanupIncomplete) as error:
        pytest.fail(str(error), pytrace=False)


@pytest.fixture
def table_counts(clean_db):
    """Return a function that counts the rows in every application table."""
    from sqlalchemy import func, select

    from app.db.base import Base
    from app.db.session import SessionLocal

    def count() -> dict[str, int]:
        with SessionLocal() as db:
            return {
                name: db.scalar(select(func.count()).select_from(table))
                for name, table in Base.metadata.tables.items()
            }

    return count
