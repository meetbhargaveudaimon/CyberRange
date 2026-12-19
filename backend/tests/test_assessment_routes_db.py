"""Submitting an assessment, through the real API (behaviour that predates XP).

Written and run against the unmodified route first, so they are the safety net
for Step 8: grading, the pass boundary, validation errors, access rules and the
fact that attempts are unlimited must all still hold once XP is added.

Needs a migrated *_test database (marker ``db``), emptied by ``clean_db``.
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import SessionLocal
from app.main import app
from app.models.assessment import AssessmentAttempt, AssessmentStatus, AttemptAnswer
from app.models.user import UserRole
from app.services.seed_all import seed_all
from assessment_helpers import (
    API,
    ORIGINAL_ANSWER_FIELDS,
    ORIGINAL_RESULT_FIELDS,
    attempt_count,
    load_assessments,
    set_passing_score,
    set_status,
    submit,
)
from progress_helpers import make_user, run_in_threads

pytestmark = pytest.mark.db


@pytest.fixture
def client(clean_db):
    seed_all()
    return TestClient(app)


@pytest.fixture
def assessment(client):
    return load_assessments()[0]


def original_fields(body: dict) -> dict:
    return {k: v for k, v in body.items() if k in ORIGINAL_RESULT_FIELDS}


# --- grading and the stored attempt -----------------------------------------------


def test_a_perfect_submission_passes_and_is_stored(client, assessment):
    user_id, headers = make_user()

    response = submit(client, headers, assessment.id, assessment.all_right)

    assert response.status_code == 200
    body = response.json()
    assert ORIGINAL_RESULT_FIELDS <= set(body)
    assert body["assessment_id"] == str(assessment.id)
    total = sum(q.points for q in assessment.questions)
    assert (body["score"], body["total_points"], body["earned_points"]) == (100.0, total, total)
    assert body["passed"] is True
    assert [a["question_id"] for a in body["answers"]] == [str(q.id) for q in assessment.questions]
    for answer in body["answers"]:
        assert set(answer) == ORIGINAL_ANSWER_FIELDS
        assert answer["is_correct"] is True

    with SessionLocal() as db:
        [attempt] = db.scalars(select(AssessmentAttempt).where(AssessmentAttempt.user_id == user_id))
        assert str(attempt.id) == body["attempt_id"] and attempt.passed is True
        assert attempt.submitted_at is not None
        stored = db.scalars(select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt.id)).all()
        assert len(stored) == len(assessment.questions)


def test_an_all_wrong_submission_fails(client, assessment):
    _, headers = make_user()

    body = submit(client, headers, assessment.id, assessment.all_wrong).json()

    assert (body["score"], body["earned_points"], body["passed"]) == (0.0, 0, False)
    assert all(a["is_correct"] is False and a["points_earned"] == 0 for a in body["answers"])


def test_the_result_never_reveals_which_option_is_correct(client, assessment):
    _, headers = make_user()

    response = submit(client, headers, assessment.id, assessment.all_wrong)

    for question in assessment.questions:
        assert str(question.correct_option_id) not in response.text


@pytest.mark.parametrize(
    "passing_score, correct, expected",
    [
        (70.0, 4, True),  # 80% against 70
        (70.0, 3, False),  # 60% against 70
        (60.0, 3, True),  # exactly on the line passes (>=)
        (60.0, 2, False),
        (100.0, 4, False),
        (100.0, 5, True),
    ],
)
def test_the_pass_mark_is_inclusive(client, assessment, passing_score, correct, expected):
    assert len(assessment.questions) == 5 and {q.points for q in assessment.questions} == {1}
    set_passing_score(assessment.id, passing_score)
    _, headers = make_user()

    body = submit(client, headers, assessment.id, assessment.body(correct)).json()

    assert body["score"] == correct / 5 * 100
    assert body["passed"] is expected


# --- invalid submissions create nothing ---------------------------------------------


def test_invalid_submissions_are_refused_and_not_stored(client, assessment):
    user_id, headers = make_user()
    good = assessment.all_right["answers"]
    other_option = next(
        o for q in assessment.questions[1:] for o in q.option_ids if o not in assessment.questions[0].option_ids
    )

    bad = {
        "duplicate question": ({"answers": good + [good[0]]}, 400),
        "missing question": ({"answers": good[:-1]}, 400),
        "unknown question": (
            {"answers": good[:-1] + [{**good[-1], "question_id": str(uuid.uuid4())}]},
            400,
        ),
        "option of another question": (
            {"answers": [{**good[0], "selected_option_id": str(other_option)}] + good[1:]},
            400,
        ),
        "unknown option": (
            {"answers": [{**good[0], "selected_option_id": str(uuid.uuid4())}] + good[1:]},
            400,
        ),
        "no answers": ({"answers": []}, 422),
        "extra field": ({**assessment.all_right, "xp": 9999}, None),  # see below
    }
    for name, (body, expected) in bad.items():
        response = submit(client, headers, assessment.id, body)
        if expected is not None:
            assert response.status_code == expected, name
        else:
            # Pydantic's default ignores unknown top-level fields; nothing it
            # carries may matter. (XP is decided on the server.)
            assert response.status_code == 200, name

    # Only the one accepted submission left a row.
    assert attempt_count(user_id) == 1


def test_an_unknown_or_unpublished_assessment_is_a_404(client, assessment):
    _, headers = make_user()
    set_status(assessment.id, AssessmentStatus.DRAFT)

    assert submit(client, headers, assessment.id, assessment.all_right).status_code == 404
    assert submit(client, headers, uuid.uuid4(), assessment.all_right).status_code == 404
    assert attempt_count() == 0


def test_only_learners_can_submit(client, assessment):
    assert submit(client, {}, assessment.id, assessment.all_right).status_code == 401
    for role in (UserRole.INSTRUCTOR, UserRole.ADMIN):
        _, headers = make_user(role)
        assert submit(client, headers, assessment.id, assessment.all_right).status_code == 403
    assert attempt_count() == 0


# --- attempts are unlimited and per learner -------------------------------------------


def test_a_learner_may_submit_as_many_times_as_they_like(client, assessment):
    user_id, headers = make_user()

    codes = [submit(client, headers, assessment.id, assessment.body(i % 6)).status_code for i in range(8)]

    assert codes == [200] * 8
    assert attempt_count(user_id, assessment.id) == 8


def test_attempt_history_lists_the_learners_own_attempts_newest_first(client, assessment):
    user_id, headers = make_user()
    _, other_headers = make_user()
    submit(client, headers, assessment.id, assessment.all_wrong)
    submit(client, headers, assessment.id, assessment.all_right)
    submit(client, other_headers, assessment.id, assessment.all_right)

    history = client.get(f"{API}/my-attempts", headers=headers).json()

    assert history["total_attempts"] == 2
    assert [a["passed"] for a in history["attempts"]] == [True, False]
    assert {a["assessment_title"] for a in history["attempts"]} == {assessment.title}


def test_parallel_submissions_are_all_stored(client, assessment):
    user_id, headers = make_user()

    results = run_in_threads(6, lambda c, i: submit(c, headers, assessment.id, assessment.all_right))

    assert all(not isinstance(r, BaseException) for r in results), results
    assert [r.status_code for r in results] == [200] * 6
    assert attempt_count(user_id, assessment.id) == 6
    assert len({r.json()["attempt_id"] for r in results}) == 6
