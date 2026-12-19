"""Lesson start and activity completion, through the real API.

These tests describe what the routes did BEFORE XP was added, so they act as a
safety net: they were written and run against the unmodified routes first,
then must keep passing after the XP hook. Only the start_lesson race test is
new behaviour (it failed on the original code; see its docstring).

Needs a migrated *_test database (marker ``db``), emptied by ``clean_db``.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.main import app
from app.models.lesson_content import ContentLevel
from app.models.progress import (
    LessonActivityProgress,
    LessonProgress,
    LessonProgressStatus,
)
from app.models.user import UserRole
from app.services.seed_all import seed_all
from progress_helpers import (
    API,
    blocks_of,
    complete,
    lesson_ids,
    make_user,
    run_in_threads,
    start,
    variant_id_of,
)

pytestmark = pytest.mark.db

# The response fields that existed before XP. They must never change.
ORIGINAL_COMPLETION_FIELDS = {
    "activity_id",
    "is_correct",
    "is_completed",
    "attempts_count",
    "explanation",
    "lesson_completion_percentage",
    "lesson_status",
}


@pytest.fixture
def client(clean_db):
    seed_all()
    return TestClient(app)


@pytest.fixture
def lesson(client):
    return lesson_ids()[0]


def progress_rows(user_id=None) -> list[LessonProgress]:
    with SessionLocal() as db:
        statement = select(LessonProgress)
        if user_id is not None:
            statement = statement.where(LessonProgress.user_id == user_id)
        return list(db.scalars(statement))


def original_fields(body: dict) -> dict:
    """The response without any field added after XP existed."""
    return {key: value for key, value in body.items() if key in ORIGINAL_COMPLETION_FIELDS}


# --- start_lesson -----------------------------------------------------------


def test_starting_a_lesson_creates_progress_at_the_chosen_level(client, lesson):
    user_id, headers = make_user()

    response = start(client, headers, lesson, "beginner")

    assert response.status_code == 200
    body = response.json()
    assert body["lesson_id"] == str(lesson)
    assert body["status"] == "in_progress"
    assert body["completion_percentage"] == 0
    assert body["selected_variant_id"] == str(variant_id_of(lesson, ContentLevel.BEGINNER))
    assert body["started_at"] is not None and body["completed_at"] is None
    assert len(progress_rows(user_id)) == 1


def test_starting_the_same_lesson_and_level_again_returns_the_same_progress(client, lesson):
    user_id, headers = make_user()

    first = start(client, headers, lesson, "beginner").json()
    second = start(client, headers, lesson, "beginner")

    assert second.status_code == 200
    assert second.json()["id"] == first["id"]
    assert len(progress_rows(user_id)) == 1


def test_a_different_level_is_refused_once_one_is_chosen(client, lesson):
    user_id, headers = make_user()
    start(client, headers, lesson, "beginner")

    response = start(client, headers, lesson, "advanced")

    assert response.status_code == 409
    assert len(progress_rows(user_id)) == 1


def test_starting_an_unknown_lesson_is_a_404(client):
    _, headers = make_user()

    assert start(client, headers, "11111111-1111-1111-1111-111111111111").status_code == 404


def test_start_and_complete_require_a_learner(client, lesson):
    block = blocks_of(lesson)[0]
    assert start(client, {}, lesson).status_code == 401
    assert complete(client, {}, lesson, block.id).status_code == 401
    for role in (UserRole.INSTRUCTOR, UserRole.ADMIN):
        _, headers = make_user(role)
        assert start(client, headers, lesson).status_code == 403
        assert complete(client, headers, lesson, block.id).status_code == 403


# --- complete_lesson_activity: behaviour that existed before XP --------------


def test_completing_before_starting_is_a_404(client, lesson):
    _, headers = make_user()

    assert complete(client, headers, lesson, blocks_of(lesson)[0].id).status_code == 404


def test_completing_a_text_activity(client, lesson):
    _, headers = make_user()
    start(client, headers, lesson)
    text_block = next(b for b in blocks_of(lesson) if b.is_text)

    response = complete(client, headers, lesson, text_block.id)

    assert response.status_code == 200
    assert original_fields(response.json()) == {
        "activity_id": str(text_block.id),
        "is_correct": None,
        "is_completed": True,
        "attempts_count": 0,
        "explanation": None,
        "lesson_completion_percentage": 33,
        "lesson_status": "in_progress",
    }


def test_completing_a_text_activity_twice_changes_nothing(client, lesson):
    _, headers = make_user()
    start(client, headers, lesson)
    text_block = next(b for b in blocks_of(lesson) if b.is_text)

    first = original_fields(complete(client, headers, lesson, text_block.id).json())
    second = complete(client, headers, lesson, text_block.id)

    assert second.status_code == 200
    assert original_fields(second.json()) == first


def test_a_wrong_answer_counts_an_attempt_and_does_not_complete(client, lesson):
    _, headers = make_user()
    start(client, headers, lesson)
    question = next(b for b in blocks_of(lesson) if not b.is_text)

    response = complete(client, headers, lesson, question.id, question.wrong_answer)

    assert response.status_code == 200
    body = response.json()
    assert (body["is_correct"], body["is_completed"], body["attempts_count"]) == (False, False, 1)
    assert body["explanation"] == question.content["explanation"]
    assert body["lesson_completion_percentage"] == 0


def test_a_right_answer_completes_and_repeats_do_not_add_attempts(client, lesson):
    _, headers = make_user()
    start(client, headers, lesson)
    question = next(b for b in blocks_of(lesson) if not b.is_text)
    complete(client, headers, lesson, question.id, question.wrong_answer)

    right = complete(client, headers, lesson, question.id, question.correct_answer).json()
    again = complete(client, headers, lesson, question.id, question.correct_answer).json()
    wrong_after = complete(client, headers, lesson, question.id, question.wrong_answer).json()

    assert (right["is_correct"], right["is_completed"], right["attempts_count"]) == (True, True, 2)
    assert (again["is_correct"], again["is_completed"], again["attempts_count"]) == (True, True, 2)
    # A completed activity is never downgraded by a later wrong answer.
    assert (wrong_after["is_correct"], wrong_after["is_completed"]) == (False, True)
    assert wrong_after["attempts_count"] == 2


def test_invalid_submissions_are_refused_and_change_nothing(client, lesson):
    user_id, headers = make_user()
    start(client, headers, lesson)
    text_block = next(b for b in blocks_of(lesson) if b.is_text)
    question = next(b for b in blocks_of(lesson) if not b.is_text)

    assert complete(client, headers, lesson, text_block.id, "an answer").status_code == 422
    assert complete(client, headers, lesson, question.id).status_code == 422
    assert complete(client, headers, lesson, question.id, "not an option").status_code == 422
    assert complete(client, headers, lesson, text_block.id, extra_field=1).status_code == 422

    with SessionLocal() as db:
        done = db.scalar(
            select(func.count())
            .select_from(LessonActivityProgress)
            .where(LessonActivityProgress.is_completed.is_(True))
        )
        attempts = db.scalar(select(func.coalesce(func.sum(LessonActivityProgress.attempts_count), 0)))
    assert (done, attempts) == (0, 0)


def test_an_activity_from_another_lesson_is_not_found(client):
    first, second = lesson_ids()[:2]
    _, headers = make_user()
    start(client, headers, first)

    other_lessons_block = blocks_of(second)[0]

    assert complete(client, headers, first, other_lessons_block.id).status_code == 404


def test_finishing_every_activity_completes_the_lesson(client, lesson):
    user_id, headers = make_user()
    start(client, headers, lesson)
    percentages, last = [], None

    for block in blocks_of(lesson):
        answer = None if block.is_text else block.correct_answer
        last = complete(client, headers, lesson, block.id, answer)
        assert last.status_code == 200
        percentages.append(last.json()["lesson_completion_percentage"])

    assert percentages == [33, 67, 100]
    assert last.json()["lesson_status"] == "completed"
    [row] = progress_rows(user_id)
    assert row.status == LessonProgressStatus.COMPLETED
    assert row.completed_at is not None and row.completion_percentage == 100


def test_one_learner_cannot_complete_activities_in_anothers_progress(client, lesson):
    owner_id, owner = make_user()
    _, intruder = make_user()
    start(client, owner, lesson)
    block = next(b for b in blocks_of(lesson) if b.is_text)

    assert complete(client, intruder, lesson, block.id).status_code == 404
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(LessonActivityProgress)) == 0


# --- start_lesson race --------------------------------------------------------
#
# Two requests from the same learner can both find "no progress yet" and both
# try to create it. The original code let the loser hit the unique key
# uq_lesson_progress_user_lesson and answered 500 "Unable to start lesson".
# These tests failed on the original code (see the Step 7 report).


def test_parallel_first_starts_all_succeed_and_create_one_row(client, lesson):
    for _ in range(6):  # a race is probabilistic; try several fresh learners
        user_id, headers = make_user()

        results = run_in_threads(8, lambda c, i: start(c, headers, lesson, "beginner"))

        assert all(not isinstance(r, BaseException) for r in results), results
        assert [r.status_code for r in results] == [200] * 8, [
            (r.status_code, r.text) for r in results
        ]
        assert len({r.json()["id"] for r in results}) == 1
        assert len(progress_rows(user_id)) == 1


def test_parallel_first_starts_at_different_levels_pick_exactly_one(client, lesson):
    for _ in range(4):
        user_id, headers = make_user()
        levels = ["beginner", "advanced"] * 4

        results = run_in_threads(8, lambda c, i: start(c, headers, lesson, levels[i]))

        assert all(not isinstance(r, BaseException) for r in results), results
        codes = [r.status_code for r in results]
        assert set(codes) <= {200, 409}, [(r.status_code, r.text) for r in results]
        [row] = progress_rows(user_id)
        winner = "beginner" if row.selected_variant_id == variant_id_of(lesson, ContentLevel.BEGINNER) else "advanced"
        # Everyone who asked for the winning level got 200; the others got 409,
        # exactly as if the requests had arrived one after another.
        for level, code in zip(levels, codes):
            assert code == (200 if level == winner else 409)


def test_parallel_starts_for_different_learners_do_not_interfere(client, lesson):
    users = [make_user() for _ in range(6)]

    results = run_in_threads(6, lambda c, i: start(c, users[i][1], lesson, "beginner"))

    assert [r.status_code for r in results] == [200] * 6
    assert len(progress_rows()) == 6
    assert len({r.json()["id"] for r in results}) == 6
