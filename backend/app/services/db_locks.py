"""PostgreSQL advisory locks for the one-off commands.

An advisory lock is a named lock that lives inside the database server. It is
not a table or a column, so it needs no migration, and it protects against
other *processes*, which an ordinary Python lock cannot do.

Two kinds are used here:

* a transaction lock (``pg_advisory_xact_lock``) waits for its turn and is
  released automatically when the transaction commits or rolls back;
* a session lock (``pg_try_advisory_lock``) refuses at once if someone else
  holds it, and is released when the holder lets go, or when its database
  connection ends for any reason (including a crash).

Limitation: advisory locks are per database server connection. They would not
work through a connection pooler in transaction mode (for example pgbouncer),
which this project does not use.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db.session import engine

# Arbitrary fixed numbers. Each lock needs its own, and they only have to be
# different from one another within this application.
ADMIN_CREATION_LOCK = 7_340_101
SEED_RUN_LOCK = 7_340_102

LOCK_NOT_AVAILABLE = "55P03"  # PostgreSQL error code raised by lock_timeout


class LockUnavailable(RuntimeError):
    """Another process holds the lock (or held it for too long)."""


def lock_for_transaction(db: Session, key: int, timeout: str) -> None:
    """Wait up to ``timeout`` for the lock, then keep it until the transaction ends.

    Call this before reading the data that the decision depends on. Statements
    that run after the lock is granted see everything the previous holder
    committed (PostgreSQL's default READ COMMITTED level takes a fresh view for
    each statement).
    """
    # The third argument (true) makes this the SQL "SET LOCAL": it applies to
    # this transaction only and cannot leak into other work on the connection.
    db.execute(
        text("SELECT set_config('lock_timeout', :timeout, true)"),
        {"timeout": timeout},
    )

    try:
        db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})
    except OperationalError as error:
        db.rollback()

        if getattr(error.orig, "sqlstate", None) == LOCK_NOT_AVAILABLE:
            raise LockUnavailable(
                "Timed out waiting for another process to finish."
            ) from error

        raise


@contextmanager
def exclusive_run(key: int) -> Iterator[None]:
    """Hold a session lock for the length of the ``with`` block.

    Raises ``LockUnavailable`` immediately if another process already holds it.
    """
    # AUTOCOMMIT keeps this connection from sitting inside an open transaction
    # while it only exists to hold the lock.
    connection = engine.connect().execution_options(
        isolation_level="AUTOCOMMIT"
    )

    try:
        acquired = connection.execute(
            text("SELECT pg_try_advisory_lock(:key)"), {"key": key}
        ).scalar()

        if not acquired:
            raise LockUnavailable("Another process holds this lock.")

        try:
            yield
        finally:
            try:
                connection.execute(
                    text("SELECT pg_advisory_unlock(:key)"), {"key": key}
                )
            except Exception:
                # If the unlock cannot be confirmed, close the real database
                # connection instead of returning it to the pool: that always
                # releases the lock.
                connection.invalidate()
    finally:
        connection.close()
