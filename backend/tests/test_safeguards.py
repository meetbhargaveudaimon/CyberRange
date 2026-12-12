"""The rule that decides whether database tests may delete data.

No database is needed: the rule is a plain function, and one test runs a
nested pytest against an unreachable address to prove that blocked tests are
skipped before any connection is attempted.
"""

import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

from safeguards import (
    OPT_IN_VARIABLE,
    CleanupIncomplete,
    RefusedToEmptyDatabase,
    cleaned_database,
    destructive_tests_blocked_reason,
    empty_application_tables,
    project_migration_heads,
    verify_tables_empty,
)

BACKEND_DIR = Path(__file__).resolve().parents[1]


def reason(database="cyberrange_test", host="127.0.0.1", opt_in="1"):
    return destructive_tests_blocked_reason(database, host, opt_in)


def test_all_three_conditions_together_allow_the_tests():
    assert reason() is None
    assert reason(host="localhost") is None
    assert reason(host="::1") is None


@pytest.mark.parametrize(
    "database", ["cyberrange", "cyberrange_dev", "test_cyberrange", "prod"]
)
def test_a_database_name_that_does_not_end_in_test_is_blocked(database):
    assert "_test" in reason(database=database)


@pytest.mark.parametrize(
    "host", ["db.example.com", "10.0.0.5", "192.168.1.20", "0.0.0.0", ""]
)
def test_a_database_on_another_machine_is_blocked(host):
    assert "on this machine" in reason(host=host)


@pytest.mark.parametrize(
    "opt_in", [None, "", "0", "true", "yes", "TRUE", " 1", "1 ", "11"]
)
def test_the_opt_in_must_be_exactly_one(opt_in):
    message = reason(opt_in=opt_in)

    assert message is not None
    assert f"{OPT_IN_VARIABLE}=1" in message


def test_the_message_names_the_database_so_the_person_can_check_it():
    assert "'cyberrange_test'" in reason(opt_in=None)


def test_the_opt_in_alone_does_not_unlock_a_real_database_name():
    # Opting in is not enough: the name and host rules still apply.
    assert reason(database="cyberrange", opt_in="1") is not None
    assert reason(host="db.example.com", opt_in="1") is not None


def test_without_the_opt_in_database_tests_skip_before_connecting():
    """Run the real database tests with every condition met except the opt-in.

    The address points at a closed port. If any test tried to connect it would
    error, not skip, so a clean all-skipped result proves that nothing
    connected, and therefore nothing could be deleted.
    """
    environment = {
        key: value
        for key, value in os.environ.items()
        if key != OPT_IN_VARIABLE
    }
    environment.update(
        POSTGRES_HOST="127.0.0.1", POSTGRES_PORT="1", POSTGRES_DB="x_test"
    )

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/test_seeds_db.py",
            "tests/test_create_admin_db.py",
            "tests/test_locks_db.py",
            "tests/test_cleanup_db.py",
            "-q",
            "-rs",
            "-p",
            "no:cacheprovider",
        ],
        cwd=BACKEND_DIR,
        env=environment,
        capture_output=True,
        text=True,
    )
    output = result.stdout + result.stderr

    assert result.returncode == 0, output[-800:]
    assert "skipped" in output
    assert "passed" not in output
    assert "error" not in output.lower().replace("errors", "")
    assert f"{OPT_IN_VARIABLE}=1" in output


# --- The single guarded cleanup ---------------------------------------------
# A stand-in engine records every statement, so these tests show the order of
# the steps and the number of connections without needing a database.

HEAD = "head0001"


class FakeResult:
    def __init__(self, value):
        self.value = value

    def scalar(self):
        return self.value

    def scalars(self):
        return self

    def all(self):
        return list(self.value)


class FakeConnection:
    def __init__(self, engine: "FakeEngine"):
        self.engine = engine
        self.statements: list[str] = []

    def execute(self, statement):
        sql = str(statement)
        self.statements.append(sql)
        self.engine.events.append(sql)

        if "current_database" in sql:
            return FakeResult(self.engine.database)

        if "to_regclass" in sql:
            return FakeResult(
                "alembic_version" if self.engine.has_version_table else None
            )

        if "version_num" in sql:
            return FakeResult(self.engine.versions)

        if sql.startswith("SELECT count(*)"):
            table = sql.split('"')[1]
            return FakeResult(self.engine.row_counts.get(table, 0))

        return FakeResult(None)


class FakeEngine:
    """Records what the cleanup does. ``begin()`` and ``connect()`` both work,
    and each call is logged so a test can see which one was used."""

    def __init__(
        self,
        database: str = "cyberrange_test",
        versions: tuple[str, ...] = (HEAD,),
        has_version_table: bool = True,
        row_counts: dict[str, int] | None = None,
    ):
        self.database = database
        self.versions = list(versions)
        self.has_version_table = has_version_table
        self.row_counts = row_counts or {}
        self.begun: list[FakeConnection] = []
        self.connected: list[FakeConnection] = []
        self.events: list[str] = []

    @contextmanager
    def begin(self):
        connection = FakeConnection(self)
        self.begun.append(connection)
        self.events.append("<begin>")
        yield connection

    @contextmanager
    def connect(self):
        connection = FakeConnection(self)
        self.connected.append(connection)
        self.events.append("<connect>")
        yield connection


def truncations(connection: FakeConnection) -> list[str]:
    return [sql for sql in connection.statements if "TRUNCATE" in sql]


def test_cleanup_runs_every_check_then_truncates_on_one_connection():
    engine = FakeEngine()

    empty_application_tables(engine, ["users", "lessons"], [HEAD])

    # One transaction did everything, and no other connection was opened.
    assert len(engine.begun) == 1
    assert engine.connected == []

    statements = engine.begun[0].statements

    assert "to_regclass" in statements[0]
    assert "version_num" in statements[1]
    assert "current_database" in statements[2]
    assert 'TRUNCATE TABLE "users", "lessons" CASCADE' in statements[3]
    assert len(statements) == 4

    # The real-name check is the last step before the TRUNCATE.
    assert "current_database" in statements[-2]


@pytest.mark.parametrize(
    "database", ["cyberrange", "cyberrange_dev", "test_cyberrange", "postgres"]
)
def test_cleanup_refuses_a_database_whose_real_name_is_not_a_test_name(
    database,
):
    engine = FakeEngine(database=database)

    with pytest.raises(RefusedToEmptyDatabase) as refusal:
        empty_application_tables(engine, ["users"], [HEAD])

    assert f"'{database}'" in str(refusal.value)
    assert "Nothing was deleted" in str(refusal.value)
    assert truncations(engine.begun[0]) == []


def test_cleanup_refuses_a_database_with_no_migration_table():
    engine = FakeEngine(has_version_table=False)

    with pytest.raises(RefusedToEmptyDatabase) as refusal:
        empty_application_tables(engine, ["users"], [HEAD])

    assert "alembic upgrade head" in str(refusal.value)
    assert truncations(engine.begun[0]) == []


@pytest.mark.parametrize(
    "recorded, shown",
    [
        ((), "none recorded"),  # migration table exists but is empty
        (("older001",), "older001"),  # outdated
        (("unknown99",), "unknown99"),  # a revision this project does not have
        ((HEAD, "extra002"), "extra002"),  # more than one revision recorded
    ],
)
def test_cleanup_refuses_an_empty_outdated_or_invalid_migration_state(
    recorded, shown
):
    engine = FakeEngine(versions=recorded)

    with pytest.raises(RefusedToEmptyDatabase) as refusal:
        empty_application_tables(engine, ["users"], [HEAD])

    message = str(refusal.value)

    assert shown in message
    assert HEAD in message
    assert "Nothing was deleted" in message
    assert truncations(engine.begun[0]) == []
    # It stops at the migration check: the name check and TRUNCATE never ran.
    assert not any("current_database" in sql for sql in engine.begun[0].statements)


def test_cleanup_accepts_several_heads_in_any_order():
    engine = FakeEngine(versions=("bbb", "aaa"))

    empty_application_tables(engine, ["users"], ["aaa", "bbb"])

    assert len(truncations(engine.begun[0])) == 1


def test_cleanup_refuses_when_the_project_head_is_unknown_without_connecting():
    engine = FakeEngine()

    with pytest.raises(RefusedToEmptyDatabase):
        empty_application_tables(engine, ["users"], [])

    assert engine.begun == [] and engine.connected == []


def test_every_cleanup_call_runs_the_guard_again():
    # The cleanup before a test and the cleanup after it are separate calls.
    # Each one must do its own checks; neither may rely on an earlier one.
    engine = FakeEngine()

    empty_application_tables(engine, ["users"], [HEAD])
    engine.database = "cyberrange"  # the connection now reaches another database

    with pytest.raises(RefusedToEmptyDatabase):
        empty_application_tables(engine, ["users"], [HEAD])

    assert len(engine.begun) == 2
    assert len(truncations(engine.begun[0])) == 1
    assert truncations(engine.begun[1]) == []

    engine.database = "cyberrange_test"
    engine.versions = ["older001"]  # and now the schema is out of date

    with pytest.raises(RefusedToEmptyDatabase):
        empty_application_tables(engine, ["users"], [HEAD])

    assert truncations(engine.begun[2]) == []


def test_the_project_has_exactly_one_migration_head():
    heads = project_migration_heads()

    assert len(heads) == 1
    assert all(len(head) >= 8 for head in heads)


# --- Verifying that the cleanup really emptied the tables --------------------


def test_verification_passes_when_every_table_is_empty():
    verify_tables_empty(FakeEngine(), ["users", "lessons"])


def test_verification_names_every_table_that_still_has_rows():
    engine = FakeEngine(row_counts={"users": 2, "lessons": 0, "modules": 5})

    with pytest.raises(CleanupIncomplete) as failure:
        verify_tables_empty(engine, ["users", "lessons", "modules"])

    message = str(failure.value)

    assert "users=2" in message
    assert "modules=5" in message
    assert "lessons" not in message


def test_cleaned_database_cleans_and_verifies_before_and_after_the_block():
    engine = FakeEngine()
    events = []

    with cleaned_database(engine, ["users"], [HEAD]):
        events.append("block")
        engine.events.append("<block>")

    kinds = [
        entry for entry in engine.events if entry.startswith("<")
    ]

    # clean, verify, the block, then clean and verify again.
    assert kinds == ["<begin>", "<connect>", "<block>", "<begin>", "<connect>"]
    assert events == ["block"]


def test_cleaned_database_still_cleans_up_when_the_block_fails():
    engine = FakeEngine()

    with pytest.raises(ValueError):
        with cleaned_database(engine, ["users"], [HEAD]):
            raise ValueError("the test body failed")

    # Two guarded cleanups ran, even though the block raised.
    assert len(engine.begun) == 2
    assert all(len(truncations(c)) == 1 for c in engine.begun)


def test_cleaned_database_reports_rows_left_after_the_block():
    engine = FakeEngine()

    with pytest.raises(CleanupIncomplete):
        with cleaned_database(engine, ["users"], [HEAD]):
            # Simulate a cleanup that does not remove the data again.
            engine.row_counts = {"users": 1}


def test_cleaned_database_does_not_run_the_block_if_the_first_check_fails():
    engine = FakeEngine(database="cyberrange")
    ran = []

    with pytest.raises(RefusedToEmptyDatabase):
        with cleaned_database(engine, ["users"], [HEAD]):
            ran.append("block")

    assert ran == []


def test_truncate_exists_only_in_the_guarded_procedure():
    """No other test code may delete data, so no cleanup can skip the guard."""
    allowed = {"safeguards.py", "test_safeguards.py"}
    offenders = [
        path.name
        for path in (BACKEND_DIR / "tests").glob("*.py")
        if path.name not in allowed and "TRUNCATE" in path.read_text().upper()
    ]

    assert offenders == []


def test_the_clean_db_fixture_goes_through_the_guarded_cleanup():
    """The fixture must use cleaned_database, not call the lower steps itself."""
    source = (BACKEND_DIR / "tests" / "conftest.py").read_text()

    assert "cleaned_database(" in source
    assert "empty_application_tables" not in source
    assert "verify_tables_empty" not in source
