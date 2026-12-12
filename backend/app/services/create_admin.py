"""Create the first administrator account.

    uv run python -m app.services.create_admin --email you@example.com \\
        --full-name "Your Name"

The password is never a command-line argument, because arguments can be read
from shell history and the process list. It is read from a hidden prompt, or,
for scripts, from the CYBERRANGE_ADMIN_PASSWORD environment variable. Nothing
here is read from a committed file.

The command refuses to run if the email is already registered or if an
administrator already exists. Later administrators are managed through the
admin API by an existing administrator. A PostgreSQL advisory lock makes the
"no administrator yet" check and the insert one step, so two simultaneous runs
cannot both succeed.
"""

import argparse
import getpass
import os
import sys

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

# Registers every model so relationship names resolve (see seed_learning.py).
import app.db.base  # noqa: F401
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User, UserRole
from app.schemas.auth import UserRegister
from app.services.db_locks import (
    ADMIN_CREATION_LOCK,
    LockUnavailable,
    lock_for_transaction,
)

PASSWORD_ENV_VAR = "CYBERRANGE_ADMIN_PASSWORD"

# How long to wait for another create_admin run before giving up.
ADMIN_LOCK_TIMEOUT = "30s"

EXIT_OK = 0
EXIT_REFUSED = 1
EXIT_INVALID_INPUT = 2


class AdminCreationError(Exception):
    """The admin cannot be created; the message is safe to show."""

    def __init__(self, message: str, exit_code: int):
        super().__init__(message)
        self.exit_code = exit_code


def read_password() -> str:
    password = os.environ.get(PASSWORD_ENV_VAR)

    if password:
        return password

    if not sys.stdin.isatty():
        raise AdminCreationError(
            f"No password supplied. Set {PASSWORD_ENV_VAR}, or run this "
            "command in a terminal to be prompted.",
            EXIT_INVALID_INPUT,
        )

    password = getpass.getpass("Password: ")
    confirmation = getpass.getpass("Repeat password: ")

    if password != confirmation:
        raise AdminCreationError("The passwords do not match.", EXIT_INVALID_INPUT)

    return password


def validate_input(full_name: str, email: str, password: str) -> UserRegister:
    """Apply the same rules as public registration.

    Only the field name and the rule are reported. pydantic's own error text
    can echo the rejected value, which would print the password.
    """
    try:
        return UserRegister(full_name=full_name, email=email, password=password)
    except ValidationError as error:
        problems = [
            f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
            for item in error.errors()
        ]
        raise AdminCreationError(
            "Invalid input: " + "; ".join(problems), EXIT_INVALID_INPUT
        )


def create_admin(full_name: str, email: str, password: str) -> User:
    data = validate_input(full_name, email, password)
    normalised_email = str(data.email).strip().lower()

    with SessionLocal() as db:
        # Take the lock before reading anything. Two runs started at the same
        # moment would otherwise both see "no administrator yet" and both
        # create one. With the lock the second run waits, then sees the first
        # run's committed administrator and refuses. The lock is released when
        # this transaction ends.
        try:
            lock_for_transaction(
                db, ADMIN_CREATION_LOCK, ADMIN_LOCK_TIMEOUT
            )
        except LockUnavailable:
            raise AdminCreationError(
                "Another administrator is being created at the moment. "
                "Try again shortly. Nothing was changed.",
                EXIT_REFUSED,
            )

        if db.scalar(select(User).where(User.email == normalised_email)):
            raise AdminCreationError(
                "An account with this email already exists. Nothing was "
                "changed.",
                EXIT_REFUSED,
            )

        admin_count = db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == UserRole.ADMIN)
        )

        if admin_count:
            raise AdminCreationError(
                "An administrator already exists. Use the admin API to "
                "manage roles. Nothing was changed.",
                EXIT_REFUSED,
            )

        admin = User(
            full_name=data.full_name.strip(),
            email=normalised_email,
            password_hash=hash_password(data.password),
            role=UserRole.ADMIN,
            is_active=True,
        )

        db.add(admin)

        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise AdminCreationError(
                "An account with this email already exists. Nothing was "
                "changed.",
                EXIT_REFUSED,
            )

        db.refresh(admin)
        return admin


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Create the first CyberRange administrator."
    )
    parser.add_argument("--email", required=True)
    parser.add_argument("--full-name", required=True)
    arguments = parser.parse_args(argv)

    try:
        password = read_password()
        admin = create_admin(arguments.full_name, arguments.email, password)
    except AdminCreationError as error:
        print(f"Error: {error}", file=sys.stderr)
        return error.exit_code

    print(f"Created administrator {admin.email} (id {admin.id}).")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
