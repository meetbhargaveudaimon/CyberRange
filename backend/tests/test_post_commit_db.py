"""A request must never report failure for work that was already saved.

Once ``commit()`` has returned, the progress and XP are permanent. Anything that
goes wrong AFTER that point (a refresh, a reload, a dropped connection) must not
turn into an error response that suggests nothing was saved. The routes are
built so that nothing touches the database after the commit; these tests prove
it with a tripwire: after the route's own commit succeeds, every further use of
the session raises a database error. The request must still succeed.

Pre-commit failures are covered in test_xp_award_routes_db.py (they roll back
and return the retryable 503).

Needs a migrated *_test database (marker ``db``).
"""

import pytest
from fastapi.testclient import TestClient
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.main import app
from app.models.progress import LessonProgress
from app.services.seed_all import seed_all
from progress_helpers import blocks_of, complete, lesson_ids, make_user, start

pytestmark = pytest.mark.db

SESSION_METHODS = ["execute", "scalar", "scalars", "get", "refresh", "flush", "commit"]


class PostCommitTripwire:
    """After a commit made inside the context, any Session use raises."""

    def __init__(self, monkeypatch):
        self.monkeypatch = monkeypatch
        self.armed = False
        self.commits = 0
        self.blocked_calls: list[str] = []

    def __enter__(self):
        real_commit = Session.commit

        def commit(session):
            if self.armed:
                self.blocked_calls.append("commit")
                raise OperationalError("COMMIT", {}, Exception("database went away"))
            real_commit(session)
            self.commits += 1
            self.armed = True

        self.monkeypatch.setattr(Session, "commit", commit)

        for name in SESSION_METHODS:
            if name == "commit":
                continue
            real = getattr(Session, name)

            def guarded(session, *args, _real=real, _name=name, **kwargs):
                if self.armed:
                    self.blocked_calls.append(_name)
                    raise OperationalError(_name, {}, Exception("database went away"))
                return _real(session, *args, **kwargs)

            self.monkeypatch.setattr(Session, name, guarded)
        return self

    def __exit__(self, *_exc):
        self.monkeypatch.undo()


@pytest.fixture
def client(clean_db):
    seed_all()
    return TestClient(app)


@pytest.fixture
def lesson(client):
    return lesson_ids()[0]


def stored_progress(user_id, lesson_id):
    with SessionLocal() as db:
        return db.scalar(
            select(LessonProgress).where(
                LessonProgress.user_id == user_id, LessonProgress.lesson_id == lesson_id
            )
        )


def ledger_amounts(user_id) -> list[int]:
    from app.models.xp import XpAward

    with SessionLocal() as db:
        return list(db.scalars(select(XpAward.amount).where(XpAward.user_id == user_id)))


# --- complete_lesson_activity ---------------------------------------------------


def test_a_refresh_failure_after_a_successful_commit_is_not_an_error(client, lesson, monkeypatch):
    """The review finding, exactly: commit succeeds, a refresh then fails."""
    user_id, headers = make_user()
    start(client, headers, lesson)
    block = next(b for b in blocks_of(lesson) if b.is_text)

    def refresh_fails(self, *_args, **_kwargs):
        raise OperationalError("refresh", {}, Exception("connection lost"))

    monkeypatch.setattr(Session, "refresh", refresh_fails)
    response = complete(client, headers, lesson, block.id)
    monkeypatch.undo()

    assert response.status_code == 200, response.text
    assert response.json()["is_completed"] is True
    assert response.json()["xp"]["awarded"] == 5
    assert ledger_amounts(user_id) == [5]  # it really was saved


def test_nothing_touches_the_database_after_the_completion_commit(client, lesson, monkeypatch):
    user_id, headers = make_user()
    start(client, headers, lesson)
    block = next(b for b in blocks_of(lesson) if b.is_text)

    with PostCommitTripwire(monkeypatch) as tripwire:
        response = complete(client, headers, lesson, block.id)

    assert tripwire.commits == 1 and tripwire.armed
    assert tripwire.blocked_calls == [], tripwire.blocked_calls
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["is_completed"], body["lesson_completion_percentage"]) == (True, 33)
    assert body["xp"]["awarded"] == 5 and body["xp"]["total_xp"] == 5
    assert ledger_amounts(user_id) == [5]


def test_the_response_after_the_commit_matches_the_saved_data(client, lesson, monkeypatch):
    """Building the answer before the commit must not change what it says."""
    user_id, headers = make_user()
    start(client, headers, lesson)
    blocks = blocks_of(lesson)
    last = None

    for block in blocks:
        answer = None if block.is_text else block.correct_answer
        with PostCommitTripwire(monkeypatch):
            last = complete(client, headers, lesson, block.id, answer)
        assert last.status_code == 200, last.text

    body = last.json()
    saved = stored_progress(user_id, lesson)
    assert body["lesson_status"] == saved.status.value == "completed"
    assert body["lesson_completion_percentage"] == saved.completion_percentage == 100
    assert body["xp"]["total_xp"] == sum(ledger_amounts(user_id))


# --- start_lesson -----------------------------------------------------------------


def test_nothing_touches_the_database_after_a_new_lesson_is_started(client, lesson, monkeypatch):
    user_id, headers = make_user()

    with PostCommitTripwire(monkeypatch) as tripwire:
        response = start(client, headers, lesson)

    assert tripwire.commits == 1
    assert tripwire.blocked_calls == [], tripwire.blocked_calls
    assert response.status_code == 200, response.text
    saved = stored_progress(user_id, lesson)
    body = response.json()
    assert body["id"] == str(saved.id)
    assert body["status"] == "in_progress" and body["completion_percentage"] == 0
    # The timestamps in the answer are the ones the database stored.
    assert datetime.fromisoformat(body["created_at"]) == saved.created_at
    assert datetime.fromisoformat(body["updated_at"]) == saved.updated_at


def test_a_refresh_failure_after_starting_a_lesson_is_not_an_error(client, lesson, monkeypatch):
    user_id, headers = make_user()

    def refresh_fails(self, *_args, **_kwargs):
        raise OperationalError("refresh", {}, Exception("connection lost"))

    monkeypatch.setattr(Session, "refresh", refresh_fails)
    response = start(client, headers, lesson)
    monkeypatch.undo()

    assert response.status_code == 200, response.text
    assert stored_progress(user_id, lesson) is not None


def test_filling_in_a_missing_level_touches_nothing_after_the_commit(client, lesson, monkeypatch):
    """Older progress rows can have no selected level; starting then fills it in."""
    user_id, headers = make_user()
    start(client, headers, lesson)
    with SessionLocal() as db:
        db.execute(
            update(LessonProgress)
            .where(LessonProgress.user_id == user_id)
            .values(selected_variant_id=None)
        )
        db.commit()

    with PostCommitTripwire(monkeypatch) as tripwire:
        response = start(client, headers, lesson)

    assert tripwire.commits == 1 and tripwire.blocked_calls == [], tripwire.blocked_calls
    assert response.status_code == 200, response.text
    saved = stored_progress(user_id, lesson)
    assert saved.selected_variant_id is not None
    assert response.json()["selected_variant_id"] == str(saved.selected_variant_id)
    assert datetime.fromisoformat(response.json()["updated_at"]) == saved.updated_at
