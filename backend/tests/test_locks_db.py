"""Concurrency safeguards against a real database (a migrated *_test database).

Both commands are protected by PostgreSQL advisory locks (see db_locks.py).
Each test controls the lock itself, so the timing is deterministic: it holds
the lock, starts the competing processes, waits until the database confirms
that they are waiting, and only then lets go.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from sqlalchemy import func, select, text

import app.services.create_admin as create_admin_module
from app.db.session import SessionLocal, engine
from app.models.user import User, UserRole
from app.services.create_admin import PASSWORD_ENV_VAR, main
from app.services.db_locks import (
    ADMIN_CREATION_LOCK,
    SEED_RUN_LOCK,
    LockUnavailable,
    exclusive_run,
)
from app.services.seed_common import SeedError, run_command

pytestmark = pytest.mark.db

BACKEND_DIR = Path(__file__).resolve().parents[1]
PASSWORD = "correct-horse-battery"
ARGS = ["--email", "admin@example.com", "--full-name", "First Admin"]


@pytest.fixture(autouse=True)
def password_from_environment(clean_db, monkeypatch):
    monkeypatch.setenv(PASSWORD_ENV_VAR, PASSWORD)


def run_module(module: str, *arguments: str) -> subprocess.Popen:
    """Start ``python -m <module>`` as a separate process, like a real run."""
    return subprocess.Popen(
        [sys.executable, "-m", module, *arguments],
        cwd=BACKEND_DIR,
        env={**os.environ, PASSWORD_ENV_VAR: PASSWORD},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def admin_count() -> int:
    with SessionLocal() as db:
        return db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == UserRole.ADMIN)
        )


def waiting_for(key: int) -> int:
    """How many database connections are queued for this advisory lock."""
    with engine.connect() as connection:
        return connection.execute(
            text(
                "SELECT count(*) FROM pg_locks "
                "WHERE locktype = 'advisory' AND NOT granted "
                "AND objid = :key"
            ),
            {"key": key},
        ).scalar()


def wait_until(condition, seconds: float = 30.0) -> bool:
    deadline = time.monotonic() + seconds

    while time.monotonic() < deadline:
        if condition():
            return True

        time.sleep(0.1)

    return False


# --- First administrator -----------------------------------------------------


def test_two_simultaneous_create_admin_runs_create_exactly_one_admin():
    with engine.connect() as holder:
        # Hold the lock so both runs start, then queue behind it together.
        holder.execute(
            text("SELECT pg_advisory_xact_lock(:key)"),
            {"key": ADMIN_CREATION_LOCK},
        )

        first = run_module(
            "app.services.create_admin",
            "--email", "first@example.com", "--full-name", "First",
        )
        second = run_module(
            "app.services.create_admin",
            "--email", "second@example.com", "--full-name", "Second",
        )

        try:
            both_waiting = wait_until(
                lambda: waiting_for(ADMIN_CREATION_LOCK) == 2
            )
            assert both_waiting, (
                "Both runs should be queued on the lock; they were not, so "
                "nothing stops them racing."
            )
            assert admin_count() == 0
        finally:
            holder.rollback()  # ends the transaction and releases the lock

        results = []

        for process in (first, second):
            stdout, stderr = process.communicate(timeout=60)
            results.append((process.returncode, stdout + stderr))

    codes = sorted(code for code, _output in results)

    assert codes == [0, 1], results
    assert admin_count() == 1

    refused = next(output for code, output in results if code == 1)

    assert "administrator already exists" in refused
    assert PASSWORD not in refused


def test_waiting_for_the_admin_lock_times_out_without_changing_anything(
    monkeypatch, capsys
):
    monkeypatch.setattr(create_admin_module, "ADMIN_LOCK_TIMEOUT", "300ms")

    with engine.connect() as holder:
        holder.execute(
            text("SELECT pg_advisory_xact_lock(:key)"),
            {"key": ADMIN_CREATION_LOCK},
        )

        assert main(ARGS) == 1
        holder.rollback()

    assert "Another administrator is being created" in capsys.readouterr().err
    assert admin_count() == 0

    # Once the lock is free the same command succeeds.
    assert main(ARGS) == 0
    assert admin_count() == 1


def test_the_admin_lock_is_released_after_a_refusal():
    assert main(ARGS) == 0
    assert main(["--email", "other@example.com", "--full-name", "Other"]) == 1

    # A refusal ended its transaction too, so nothing is left holding the lock.
    assert waiting_for(ADMIN_CREATION_LOCK) == 0

    with engine.connect() as connection:
        free = connection.execute(
            text("SELECT pg_try_advisory_xact_lock(:key)"),
            {"key": ADMIN_CREATION_LOCK},
        ).scalar()

    assert free is True


# --- Seed commands -----------------------------------------------------------


def test_a_second_holder_is_refused_and_the_lock_is_free_afterwards():
    with exclusive_run(SEED_RUN_LOCK):
        with pytest.raises(LockUnavailable):
            with exclusive_run(SEED_RUN_LOCK):
                pass

    with exclusive_run(SEED_RUN_LOCK):
        pass


def test_the_seed_lock_is_released_when_the_work_inside_it_fails():
    with pytest.raises(ValueError):
        with exclusive_run(SEED_RUN_LOCK):
            raise ValueError("work failed")

    with exclusive_run(SEED_RUN_LOCK):
        pass


def test_the_seed_lock_is_released_if_the_holder_process_is_killed():
    code = (
        "import app.db.base\n"
        "from app.services.db_locks import SEED_RUN_LOCK, exclusive_run\n"
        "import time\n"
        "with exclusive_run(SEED_RUN_LOCK):\n"
        "    print('held', flush=True)\n"
        "    time.sleep(120)\n"
    )
    holder = subprocess.Popen(
        [sys.executable, "-c", code],
        cwd=BACKEND_DIR,
        stdout=subprocess.PIPE,
        text=True,
    )

    try:
        assert holder.stdout.readline().strip() == "held"

        with pytest.raises(LockUnavailable):
            with exclusive_run(SEED_RUN_LOCK):
                pass
    finally:
        holder.kill()  # a crash: no chance to clean up
        holder.wait(timeout=10)

    def lock_is_free() -> bool:
        try:
            with exclusive_run(SEED_RUN_LOCK):
                return True
        except LockUnavailable:
            return False

    assert wait_until(lock_is_free, seconds=10)


def test_run_command_refuses_while_another_seed_command_runs(capsys):
    calls = []

    with exclusive_run(SEED_RUN_LOCK):
        with pytest.raises(SystemExit) as exit_info:
            run_command(lambda: calls.append("ran"))

    assert exit_info.value.code == 1
    assert calls == []
    assert "already running" in capsys.readouterr().err


def test_run_command_releases_the_lock_after_a_clean_error(capsys):
    def failing():
        raise SeedError("a dependency is missing")

    with pytest.raises(SystemExit) as exit_info:
        run_command(failing)

    assert exit_info.value.code == 1
    assert "a dependency is missing" in capsys.readouterr().err

    calls = []
    run_command(lambda: calls.append("ran"))

    assert calls == ["ran"]


def test_a_second_seed_all_process_is_refused_and_writes_nothing(table_counts):
    with exclusive_run(SEED_RUN_LOCK):
        process = run_module("app.services.seed_all")
        stdout, stderr = process.communicate(timeout=60)

    assert process.returncode == 1, stdout + stderr
    assert "already running" in stderr
    assert sum(table_counts().values()) == 0

    # With the lock free the same command runs normally, twice, without
    # duplicating anything, and does not leave the lock behind.
    for _ in range(2):
        process = run_module("app.services.seed_all")
        stdout, stderr = process.communicate(timeout=120)

        assert process.returncode == 0, stdout + stderr

    counts = table_counts()

    assert counts["lessons"] == 6
    assert counts["assessments"] == 2

    with exclusive_run(SEED_RUN_LOCK):
        pass
