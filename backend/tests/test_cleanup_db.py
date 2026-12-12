"""The guarded cleanup, checked against a real migrated *_test database.

Each test is self-contained: it can be run alone, in any order, or with
``-k``. Post-test cleanup is proved by driving ``cleaned_database`` (the same
code the ``clean_db`` fixture wraps) and looking at the tables right after the
block ends, not by relying on another test having run before.
"""

import pytest
from sqlalchemy import func, select, text

import safeguards
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.user import User
from safeguards import (
    CleanupIncomplete,
    RefusedToEmptyDatabase,
    cleaned_database,
    empty_application_tables,
    project_migration_heads,
)

pytestmark = pytest.mark.db

TABLES = list(Base.metadata.tables)


def add_user(email: str = "left-behind@example.com") -> None:
    with SessionLocal() as db:
        db.add(
            User(
                email=email,
                full_name="Left Behind",
                password_hash="not-a-real-hash",
            )
        )
        db.commit()


def user_count() -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(User))


def test_the_clean_db_fixture_starts_every_test_with_empty_tables(
    clean_db, table_counts
):
    assert sum(table_counts().values()) == 0


def test_the_cleanup_after_a_block_removes_what_the_block_wrote(clean_db):
    with cleaned_database(engine, TABLES, project_migration_heads()):
        add_user()

        assert user_count() == 1

    assert user_count() == 0


def test_the_cleanup_after_a_block_runs_even_when_the_block_fails(clean_db):
    with pytest.raises(RuntimeError, match="the block failed"):
        with cleaned_database(engine, TABLES, project_migration_heads()):
            add_user()

            raise RuntimeError("the block failed")

    assert user_count() == 0


def test_a_cleanup_that_leaves_rows_behind_is_reported(clean_db, monkeypatch):
    with pytest.raises(CleanupIncomplete) as failure:
        with cleaned_database(engine, TABLES, project_migration_heads()):
            add_user()

            # From here on the "cleanup" deletes nothing, as if it were broken.
            monkeypatch.setattr(
                safeguards, "empty_application_tables", lambda *a, **k: None
            )

    assert "users=1" in str(failure.value)

    monkeypatch.undo()  # the row is still there; clean_db removes it next


def test_the_test_database_is_recorded_at_the_project_migration_head(clean_db):
    with engine.connect() as connection:
        recorded = connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalars().all()

    assert tuple(sorted(recorded)) == project_migration_heads()


def test_a_database_at_a_different_revision_is_refused_and_keeps_its_rows(
    clean_db,
):
    add_user()

    with pytest.raises(RefusedToEmptyDatabase) as refusal:
        empty_application_tables(engine, TABLES, ["not_the_project_head"])

    assert "not_the_project_head" in str(refusal.value)
    assert "Nothing was deleted" in str(refusal.value)
    assert user_count() == 1


def test_a_database_with_an_empty_migration_table_is_refused(clean_db):
    add_user()

    # Same connection state as a migrated database whose version row is gone:
    # the transaction below is rolled back, so the real table is never changed.
    with engine.connect() as connection:
        transaction = connection.begin()

        try:
            connection.execute(text("DELETE FROM alembic_version"))

            class OneConnection:
                """Make the guarded procedure run inside this open transaction."""

                @staticmethod
                def begin():
                    return _Borrowed(connection)

            with pytest.raises(RefusedToEmptyDatabase) as refusal:
                empty_application_tables(
                    OneConnection, TABLES, project_migration_heads()
                )

            assert "none recorded" in str(refusal.value)
        finally:
            transaction.rollback()

    assert user_count() == 1


class _Borrowed:
    """Hand an already-open connection to code that expects ``engine.begin()``."""

    def __init__(self, connection):
        self.connection = connection

    def __enter__(self):
        return self.connection

    def __exit__(self, *exc):
        return False
