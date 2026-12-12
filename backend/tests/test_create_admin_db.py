"""First-admin creation against a real database (a migrated *_test database)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.main import app
from app.models.user import User, UserRole
from app.services.create_admin import PASSWORD_ENV_VAR, main

pytestmark = pytest.mark.db

PASSWORD = "correct-horse-battery"
ARGS = ["--email", "admin@example.com", "--full-name", "First Admin"]


@pytest.fixture(autouse=True)
def password_from_environment(clean_db, monkeypatch):
    monkeypatch.setenv(PASSWORD_ENV_VAR, PASSWORD)


def users() -> list[User]:
    with SessionLocal() as db:
        return list(db.scalars(select(User)).all())


def test_creates_one_active_admin_with_an_argon2_hash(capsys):
    assert main(ARGS) == 0

    [admin] = users()
    output = capsys.readouterr().out

    assert admin.role == UserRole.ADMIN
    assert admin.is_active
    assert admin.email == "admin@example.com"
    assert admin.password_hash.startswith("$argon2")
    assert PASSWORD not in output
    assert admin.password_hash not in output


def test_the_new_admin_can_sign_in_through_the_api():
    assert main(ARGS) == 0

    response = TestClient(app).post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": PASSWORD},
    )

    assert response.status_code == 200
    assert response.json()["user"]["role"] == "admin"


def test_the_same_email_is_refused_even_in_a_different_case(capsys):
    assert main(ARGS) == 0

    shouting = ["--email", "ADMIN@Example.com", "--full-name", "Someone"]

    assert main(shouting) == 1
    assert len(users()) == 1
    assert "already exists" in capsys.readouterr().err


def test_a_second_admin_with_another_email_is_refused(capsys):
    assert main(ARGS) == 0

    other = ["--email", "second@example.com", "--full-name", "Second Admin"]

    assert main(other) == 1

    with SessionLocal() as db:
        admins = db.scalar(
            select(func.count()).select_from(User).where(User.role == UserRole.ADMIN)
        )

    assert admins == 1
    assert "administrator already exists" in capsys.readouterr().err


def test_an_existing_learner_is_not_promoted(capsys):
    client = TestClient(app)
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Existing Learner",
            "email": "admin@example.com",
            "password": "another-long-password",
        },
    )

    assert main(ARGS) == 1

    [user] = users()
    assert user.role == UserRole.LEARNER


def test_short_password_is_rejected_without_printing_it(monkeypatch, capsys):
    monkeypatch.setenv(PASSWORD_ENV_VAR, "short")

    assert main(ARGS) == 2

    captured = capsys.readouterr()
    assert "password" in captured.err
    assert "short" not in captured.err.replace("shortest", "")
    assert users() == []


def test_invalid_email_is_rejected(capsys):
    assert main(["--email", "not-an-email", "--full-name", "Name Here"]) == 2
    assert users() == []


def test_the_password_cannot_be_given_on_the_command_line():
    with pytest.raises(SystemExit) as stopped:
        main([*ARGS, "--password", PASSWORD])

    assert stopped.value.code == 2
    assert users() == []


def test_without_a_terminal_or_environment_password_it_refuses(monkeypatch, capsys):
    monkeypatch.delenv(PASSWORD_ENV_VAR)
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)

    assert main(ARGS) == 2
    assert users() == []
