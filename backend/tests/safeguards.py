"""The rules that decide whether database tests may delete data, and the one
procedure that deletes it.

Kept separate from conftest.py so the rules can be tested without a database.
"""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

BACKEND_DIR = Path(__file__).resolve().parents[1]

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
OPT_IN_VARIABLE = "CYBERRANGE_ALLOW_DESTRUCTIVE_TESTS"
OPT_IN_VALUE = "1"


def destructive_tests_blocked_reason(
    database: str, host: str, opt_in: str | None
) -> str | None:
    """Return why database tests must not run, or None if all three checks pass.

    The database tests delete every row in the application tables, so all of
    these must hold:

    1. the database name ends in ``_test``;
    2. the host is this machine;
    3. the person running the tests has opted in explicitly, with exactly
       ``CYBERRANGE_ALLOW_DESTRUCTIVE_TESTS=1``.

    The first reason found is returned, so the message names what to fix.
    """
    if not database.endswith("_test"):
        return (
            "db tests need POSTGRES_DB to end in '_test' "
            f"(currently '{database}')"
        )

    if host not in LOCAL_HOSTS:
        return "db tests only run against a database on this machine"

    if opt_in != OPT_IN_VALUE:
        return (
            "db tests delete every row in the application tables. Set "
            f"{OPT_IN_VARIABLE}={OPT_IN_VALUE} to confirm that "
            f"'{database}' is a throwaway test database"
        )

    return None


class RefusedToEmptyDatabase(Exception):
    """The connected database is not a safe test database. Nothing was deleted."""


class CleanupIncomplete(Exception):
    """Rows were still present after a cleanup that should have removed them."""


@lru_cache(maxsize=1)
def project_migration_heads() -> tuple[str, ...]:
    """The migration revision(s) this project's code expects a database to be at.

    Read from the migration files alone, so no database is contacted. A healthy
    project has exactly one head.
    """
    config = Config(str(BACKEND_DIR / "alembic.ini"))

    return tuple(sorted(ScriptDirectory.from_config(config).get_heads()))


def empty_application_tables(
    engine, table_names: Sequence[str], expected_heads: Sequence[str]
) -> None:
    """Empty every application table, but only in a real, current ``*_test`` database.

    This is the only place the tests delete data, and it is used for the
    cleanup before a test and again for the cleanup after it. Everything
    happens on ONE connection inside ONE transaction, so the database that was
    checked is the database that is emptied:

    1. the Alembic version table exists;
    2. the revision it records is exactly the project's migration head, so the
       schema matches the models (an empty, outdated or unknown state is
       refused);
    3. ask the server which database this connection really is, as the last
       step before deleting (the name in the settings could be wrong);
    4. truncate.

    If any check fails the transaction ends without deleting anything.
    """
    heads = sorted(expected_heads)

    if not heads:
        raise RefusedToEmptyDatabase(
            "The project's migration head is unknown, so the database cannot "
            "be checked. Nothing was deleted."
        )

    tables = ", ".join(f'"{name}"' for name in table_names)

    with engine.begin() as connection:
        has_version_table = connection.execute(
            text("SELECT to_regclass('public.alembic_version')")
        ).scalar()

        if has_version_table is None:
            raise RefusedToEmptyDatabase(
                "The test database has no schema. Run 'uv run alembic "
                "upgrade head' against it first. Nothing was deleted."
            )

        recorded = sorted(
            connection.execute(
                text("SELECT version_num FROM alembic_version")
            )
            .scalars()
            .all()
        )

        if recorded != heads:
            shown = ", ".join(recorded) if recorded else "none recorded"
            raise RefusedToEmptyDatabase(
                f"The test database is at migration revision: {shown}. The "
                f"project is at: {', '.join(heads)}. Run 'uv run alembic "
                "upgrade head' against the test database, or recreate it. "
                "Nothing was deleted."
            )

        actual = connection.execute(text("SELECT current_database()")).scalar()

        if not str(actual).endswith("_test"):
            raise RefusedToEmptyDatabase(
                f"Refusing to empty '{actual}': the connected database is "
                "not a *_test database. Nothing was deleted."
            )

        connection.execute(text(f"TRUNCATE TABLE {tables} CASCADE"))


def verify_tables_empty(engine, table_names: Sequence[str]) -> None:
    """Check, in the committed database state, that every table has no rows."""
    leftovers = {}

    with engine.connect() as connection:
        for name in table_names:
            count = connection.execute(
                text(f'SELECT count(*) FROM "{name}"')
            ).scalar()

            if count:
                leftovers[name] = count

    if leftovers:
        shown = ", ".join(f"{name}={count}" for name, count in leftovers.items())
        raise CleanupIncomplete(
            f"Tables still hold rows after cleanup: {shown}."
        )


@contextmanager
def cleaned_database(
    engine, table_names: Sequence[str], expected_heads: Sequence[str]
) -> Iterator[None]:
    """Give a block of code an empty database, and empty it again afterwards.

    Both cleanups use the same guarded procedure, and after each one the
    tables are checked to be empty. The cleanup afterwards runs even if the
    block raises. This is what the ``clean_db`` fixture wraps, so the
    behaviour can be tested directly, in any order, without a fixture.
    """

    def clean() -> None:
        empty_application_tables(engine, table_names, expected_heads)
        verify_tables_empty(engine, table_names)

    clean()

    try:
        yield
    finally:
        clean()
