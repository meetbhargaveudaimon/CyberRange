"""XP paid by POST /assessments/{id}/submit (Step 8).

Against a real migrated *_test database (marker ``db``); ``clean_db`` empties it
before and after every test. Rules under test:

* attempts are numbered per learner and assessment, safely under parallel use;
* only a PASS among the first 3 attempts can earn, and the 50 XP is paid once;
* later attempts stay allowed (unlimited practice) but are never rewarded;
* nothing a client sends changes the attempt number or the amount;
* the attempt, its answers and the award commit or roll back together, and
  nothing touches the database after the commit;
* a busy learner lock gives the documented clean 503 and consumes no attempt.
"""

import logging
import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.api.routes import assessments as assessment_routes
from app.api.routes import progress as progress_routes
from app.db.session import SessionLocal
from app.main import app
from app.models.assessment import AssessmentAttempt, AssessmentStatus, AttemptAnswer
from app.models.user import UserRole
from app.services import xp
from app.services.seed_all import seed_all
from app.services.xp import XpReward, award_xp, lock_user_for_xp
from assessment_helpers import (
    attempt_count,
    load_assessments,
    set_passing_score,
    set_status,
    submit,
)
from progress_helpers import blocks_of, complete, lesson_ids, make_user, run_in_threads, start
from test_post_commit_db import PostCommitTripwire
from test_xp_award_routes_db import SECRETS, HeldLock, give_xp, ledger, total_xp

pytestmark = pytest.mark.db

PASS_XP = 50
PROGRESS_API = "/api/v1/progress"


@pytest.fixture
def client(clean_db):
    seed_all()
    return TestClient(app)


@pytest.fixture
def assessment(client):
    return load_assessments()[0]


@pytest.fixture
def other_assessment(client):
    return load_assessments()[1]


def go(client, headers, a, right: bool = True):
    return submit(client, headers, a.id, a.all_right if right else a.all_wrong)


def xp_of(response) -> dict:
    assert response.status_code == 200, response.text
    return response.json()["xp"]


def attempt_numbers(user_id, assessment_id) -> int:
    return attempt_count(user_id, assessment_id)


def attempt_state(user_id):
    """Everything an attempt leaves behind, for before/after comparisons."""
    with SessionLocal() as db:
        attempts = db.scalar(
            select(func.count()).select_from(AssessmentAttempt).where(AssessmentAttempt.user_id == user_id)
        )
        answers = db.scalar(
            select(func.count())
            .select_from(AttemptAnswer)
            .join(AssessmentAttempt, AttemptAnswer.attempt_id == AssessmentAttempt.id)
            .where(AssessmentAttempt.user_id == user_id)
        )
        return attempts, answers, ledger(user_id)


def add_legacy_attempts(user_id, assessment_id, count: int) -> None:
    """Attempts made before XP existed: plain rows, no ledger entries."""
    with SessionLocal() as db:
        for _ in range(count):
            db.add(
                AssessmentAttempt(
                    assessment_id=assessment_id,
                    user_id=user_id,
                    score=0,
                    total_points=5,
                    earned_points=0,
                    passed=False,
                    submitted_at=datetime.now(timezone.utc),
                )
            )
        db.commit()


# --- the first pass pays ---------------------------------------------------------


def test_a_first_attempt_pass_pays_the_assessment_reward(client, assessment):
    user_id, headers = make_user()

    response = go(client, headers, assessment)

    assert response.status_code == 200
    block = xp_of(response)
    assert block == {
        "awarded": PASS_XP,
        "awards": [{"source_type": "assessment", "amount": PASS_XP}],
        "total_xp": PASS_XP,
        "level_before": 1,
        "level_after": 1,
        "leveled_up": False,
        "attempt_number": 1,
        "xp_eligible": True,
        "xp_eligible_attempts": 3,
    }
    assert ledger(user_id) == [("assessment", PASS_XP, assessment.id)]


def test_a_failed_attempt_pays_nothing_but_is_still_eligible(client, assessment):
    user_id, headers = make_user()

    block = xp_of(go(client, headers, assessment, right=False))

    assert block["awarded"] == 0 and block["awards"] == []
    assert block["attempt_number"] == 1 and block["xp_eligible"] is True
    assert ledger(user_id) == []
    assert attempt_count(user_id, assessment.id) == 1


@pytest.mark.parametrize("failures", [1, 2])
def test_failing_then_passing_within_three_attempts_pays_once(client, assessment, failures):
    user_id, headers = make_user()
    for n in range(failures):
        assert xp_of(go(client, headers, assessment, right=False))["awarded"] == 0

    block = xp_of(go(client, headers, assessment))

    assert block["attempt_number"] == failures + 1
    assert block["awarded"] == PASS_XP and block["xp_eligible"] is True
    assert ledger(user_id) == [("assessment", PASS_XP, assessment.id)]


def test_a_repeat_pass_within_the_eligible_attempts_never_pays_again(client, assessment):
    user_id, headers = make_user()
    assert xp_of(go(client, headers, assessment))["awarded"] == PASS_XP

    for expected_number in (2, 3):
        block = xp_of(go(client, headers, assessment))
        assert block["attempt_number"] == expected_number
        assert block["xp_eligible"] is True  # eligible, but already paid
        assert block["awarded"] == 0 and block["total_xp"] == PASS_XP

    assert ledger(user_id) == [("assessment", PASS_XP, assessment.id)]


def test_the_award_can_level_the_learner_up(client, assessment):
    user_id, headers = make_user()
    give_xp(user_id, 60)  # 60 + 50 = 110, past the 100 XP needed for level 2

    block = xp_of(go(client, headers, assessment))

    assert block["awarded"] == PASS_XP and block["total_xp"] == 110
    assert (block["level_before"], block["level_after"], block["leveled_up"]) == (1, 2, True)


# --- only the first three attempts can earn; practice stays unlimited ---------------


def test_a_pass_on_the_fourth_attempt_earns_nothing(client, assessment):
    user_id, headers = make_user()
    for _ in range(3):
        assert xp_of(go(client, headers, assessment, right=False))["awarded"] == 0

    response = go(client, headers, assessment)

    assert response.status_code == 200
    block = xp_of(response)
    assert response.json()["passed"] is True  # a real pass, graded as always
    assert block["attempt_number"] == 4 and block["xp_eligible"] is False
    assert block["awarded"] == 0 and block["awards"] == [] and block["total_xp"] == 0
    assert block["xp_eligible_attempts"] == 3
    assert ledger(user_id) == []
    assert attempt_count(user_id, assessment.id) == 4  # still stored as an attempt


def test_practice_after_the_third_attempt_is_unlimited_and_unrewarded(client, assessment):
    user_id, headers = make_user()
    numbers = []
    for i in range(12):
        response = go(client, headers, assessment, right=(i % 2 == 0))
        block = xp_of(response)
        numbers.append((block["attempt_number"], block["xp_eligible"]))

    assert numbers == [(n, n <= 3) for n in range(1, 13)]
    assert attempt_count(user_id, assessment.id) == 12
    # attempt 1 passed, so exactly one payment, and nothing after the third.
    assert ledger(user_id) == [("assessment", PASS_XP, assessment.id)]


def test_a_pass_on_the_third_attempt_is_the_last_one_that_can_pay(client, assessment):
    user_id, headers = make_user()
    go(client, headers, assessment, right=False)
    go(client, headers, assessment, right=False)

    block = xp_of(go(client, headers, assessment))

    assert block["attempt_number"] == 3 and block["awarded"] == PASS_XP


def test_attempts_are_counted_per_assessment(client, assessment, other_assessment):
    user_id, headers = make_user()
    for _ in range(3):
        go(client, headers, assessment, right=False)

    first_of_other = xp_of(go(client, headers, other_assessment))

    assert first_of_other["attempt_number"] == 1 and first_of_other["xp_eligible"] is True
    assert first_of_other["awarded"] == PASS_XP  # the other assessment is paid separately
    assert xp_of(go(client, headers, assessment))["attempt_number"] == 4
    assert sorted(s for _, _, s in ledger(user_id)) == [other_assessment.id]


def test_each_assessment_pays_its_own_first_pass(client, assessment, other_assessment):
    user_id, headers = make_user()

    assert xp_of(go(client, headers, assessment))["awarded"] == PASS_XP
    assert xp_of(go(client, headers, other_assessment))["awarded"] == PASS_XP

    assert total_xp(user_id) == 2 * PASS_XP
    assert {s for _, _, s in ledger(user_id)} == {assessment.id, other_assessment.id}


def test_attempts_are_counted_per_learner(client, assessment):
    (user_a, headers_a), (user_b, headers_b) = make_user(), make_user()
    for _ in range(3):
        go(client, headers_a, assessment, right=False)

    block_b = xp_of(go(client, headers_b, assessment))
    block_a = xp_of(go(client, headers_a, assessment))

    assert block_b["attempt_number"] == 1 and block_b["awarded"] == PASS_XP
    assert block_a["attempt_number"] == 4 and block_a["awarded"] == 0
    assert ledger(user_a) == [] and ledger(user_b) == [("assessment", PASS_XP, assessment.id)]


def test_attempts_made_before_xp_existed_count_toward_the_three(client, assessment):
    user_id, headers = make_user()
    add_legacy_attempts(user_id, assessment.id, 3)

    block = xp_of(go(client, headers, assessment))

    assert block["attempt_number"] == 4
    assert block["xp_eligible"] is False and block["awarded"] == 0
    assert ledger(user_id) == []


def test_two_legacy_attempts_leave_one_eligible_attempt(client, assessment):
    user_id, headers = make_user()
    add_legacy_attempts(user_id, assessment.id, 2)

    block = xp_of(go(client, headers, assessment))

    assert block["attempt_number"] == 3 and block["awarded"] == PASS_XP


def test_the_ledger_stops_a_second_payment_even_if_the_attempts_are_gone(client, assessment):
    """Attempt numbering restarts if attempt rows vanish; the ledger still holds."""
    user_id, headers = make_user()
    assert xp_of(go(client, headers, assessment))["awarded"] == PASS_XP
    with SessionLocal() as db:
        db.execute(text("DELETE FROM attempt_answers"))
        db.execute(text("DELETE FROM assessment_attempts"))
        db.commit()

    block = xp_of(go(client, headers, assessment))

    assert block["attempt_number"] == 1 and block["xp_eligible"] is True
    assert block["awarded"] == 0 and block["total_xp"] == PASS_XP
    assert ledger(user_id) == [("assessment", PASS_XP, assessment.id)]


def test_an_award_made_elsewhere_for_this_assessment_is_not_paid_twice(client, assessment):
    user_id, headers = make_user()
    with SessionLocal() as db:
        lock_user_for_xp(db, user_id)
        assert award_xp(db, user_id, XpReward.ASSESSMENT_FIRST_PASS, assessment.id) is not None
        db.commit()

    block = xp_of(go(client, headers, assessment))

    assert block["awarded"] == 0 and block["total_xp"] == PASS_XP


def test_a_pass_mark_of_zero_counts_every_first_attempt_as_a_pass(client, assessment):
    """Documented behaviour: passed = score >= passing_score, so an instructor
    who sets 0 makes any submission a pass (and the first one pays)."""
    set_passing_score(assessment.id, 0)
    user_id, headers = make_user()

    response = go(client, headers, assessment, right=False)

    assert response.json()["passed"] is True
    assert xp_of(response)["awarded"] == PASS_XP


# --- the server decides; the client cannot -----------------------------------------


@pytest.mark.parametrize(
    "extra",
    [
        {"xp": {"awarded": 9999}},
        {"awarded": 9999},
        {"amount": 9999},
        {"xp_amount": 9999, "attempt_number": 1},
        {"attempt_number": 1, "xp_eligible": True},
        {"passed": True, "score": 100, "xp": 9999},
    ],
)
def test_amounts_or_attempt_numbers_sent_by_the_client_are_ignored(client, assessment, extra):
    user_id, headers = make_user()
    add_legacy_attempts(user_id, assessment.id, 3)  # the fourth attempt cannot earn
    body = {**assessment.all_right, **extra}

    response = submit(client, headers, assessment.id, body)

    assert response.status_code == 200, response.text
    block = xp_of(response)
    assert block["attempt_number"] == 4 and block["awarded"] == 0
    assert ledger(user_id) == []


def test_amounts_in_the_url_or_headers_are_ignored(client, assessment):
    user_id, headers = make_user()

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/submit?xp=9999&amount=9999&attempt_number=9",
        json=assessment.all_right,
        headers={**headers, "X-XP": "9999", "X-Attempt-Number": "9"},
    )

    block = xp_of(response)
    assert block["awarded"] == PASS_XP and block["attempt_number"] == 1
    assert total_xp(user_id) == PASS_XP


def test_a_client_cannot_claim_a_pass_the_server_did_not_grade(client, assessment):
    user_id, headers = make_user()

    response = submit(client, headers, assessment.id, {**assessment.all_wrong, "passed": True, "score": 100})

    assert response.json()["passed"] is False and response.json()["score"] == 0
    assert xp_of(response)["awarded"] == 0 and ledger(user_id) == []


# --- requests that are refused create nothing and use up no attempt -------------------


def test_rejected_submissions_leave_no_attempt_no_xp_and_no_used_attempt_number(client, assessment):
    user_id, headers = make_user()
    duplicate = {"answers": assessment.answers(5) + assessment.answers(5)[:1]}
    missing = {"answers": assessment.answers(5)[:-1]}
    foreign_option = assessment.answers(5)
    foreign_option[0]["selected_option_id"] = str(uuid.uuid4())

    assert submit(client, headers, assessment.id, duplicate).status_code == 400
    assert submit(client, headers, assessment.id, missing).status_code == 400
    assert submit(client, headers, assessment.id, {"answers": foreign_option}).status_code == 400
    assert submit(client, headers, uuid.uuid4(), assessment.all_right).status_code == 404
    set_status(assessment.id, AssessmentStatus.DRAFT)
    assert submit(client, headers, assessment.id, assessment.all_right).status_code == 404
    set_status(assessment.id, AssessmentStatus.PUBLISHED)

    assert attempt_state(user_id) == (0, 0, [])
    block = xp_of(go(client, headers, assessment))
    assert block["attempt_number"] == 1 and block["awarded"] == PASS_XP


def test_a_refused_request_never_takes_the_learner_lock(client, assessment, monkeypatch):
    _, headers = make_user()
    calls = []
    real = assessment_routes.lock_user_for_xp
    monkeypatch.setattr(assessment_routes, "lock_user_for_xp", lambda *a, **k: (calls.append(1), real(*a, **k)))

    missing = {"answers": assessment.answers(5)[:-1]}
    assert submit(client, headers, assessment.id, missing).status_code == 400
    assert submit(client, headers, assessment.id, {"answers": []}).status_code == 422
    assert submit(client, headers, uuid.uuid4(), assessment.all_right).status_code == 404

    assert calls == []


def test_other_roles_and_anonymous_callers_get_nothing(client, assessment):
    instructor_id, instructor = make_user(UserRole.INSTRUCTOR)

    assert submit(client, instructor, assessment.id, assessment.all_right).status_code == 403
    assert submit(client, {}, assessment.id, assessment.all_right).status_code == 401

    assert attempt_state(instructor_id) == (0, 0, [])


# --- atomic: the attempt, its answers and the award succeed or fail together -----------


@pytest.mark.parametrize(
    "error, status_code, detail",
    [
        (OperationalError("stmt", {}, Exception("connection lost")), 503, progress_routes.XP_UNAVAILABLE_DETAIL),
        (IntegrityError("stmt", {}, Exception("duplicate key")), 500, "Unable to submit assessment"),
    ],
)
def test_a_failure_while_paying_rolls_back_the_attempt_and_its_answers(
    client, assessment, monkeypatch, error, status_code, detail
):
    user_id, headers = make_user()
    real = assessment_routes.award_xp

    def failing(*_args, **_kwargs):
        raise error

    monkeypatch.setattr(assessment_routes, "award_xp", failing)
    response = go(client, headers, assessment)

    assert response.status_code == status_code
    assert response.json() == {"detail": detail}
    assert attempt_state(user_id) == (0, 0, [])

    # Nothing is stuck, and the failed request did not use up attempt number 1.
    monkeypatch.setattr(assessment_routes, "award_xp", real)
    block = xp_of(go(client, headers, assessment))
    assert block["attempt_number"] == 1 and block["awarded"] == PASS_XP


@pytest.mark.parametrize("name", ["next_attempt_number", "get_total_xp", "lock_user_for_xp"])
def test_a_failure_before_the_attempt_is_stored_leaves_nothing(client, assessment, monkeypatch, name):
    user_id, headers = make_user()

    def failing(*_args, **_kwargs):
        raise OperationalError("stmt", {}, Exception("connection lost"))

    monkeypatch.setattr(assessment_routes, name, failing)
    response = go(client, headers, assessment)

    assert response.status_code == 503
    assert attempt_state(user_id) == (0, 0, [])


def test_a_failure_at_commit_time_keeps_neither_the_attempt_nor_the_xp(client, assessment, monkeypatch):
    user_id, headers = make_user()

    def failing_commit(self):
        raise OperationalError("COMMIT", {}, Exception("server closed the connection"))

    with monkeypatch.context() as patched:
        patched.setattr(Session, "commit", failing_commit)
        response = go(client, headers, assessment)

    assert response.status_code == 503
    assert response.json() == {"detail": progress_routes.XP_UNAVAILABLE_DETAIL}
    assert attempt_state(user_id) == (0, 0, [])
    assert xp_of(go(client, headers, assessment))["attempt_number"] == 1


def test_a_bug_after_the_award_still_rolls_everything_back(client, assessment, monkeypatch):
    user_id, headers = make_user()

    def explode(*_args, **_kwargs):
        raise RuntimeError("boom with internal detail")

    monkeypatch.setattr(assessment_routes, "award_info", explode)  # runs after the award
    failing = TestClient(app, raise_server_exceptions=False)

    response = go(failing, headers, assessment)

    assert response.status_code == 500
    assert response.json() == {"detail": "Unable to submit assessment"}
    assert "internal detail" not in response.text
    assert attempt_state(user_id) == (0, 0, [])


def test_a_failed_pass_attempt_pays_nothing_even_if_the_award_step_runs_late(client, assessment, monkeypatch):
    """No award call at all for an attempt that did not pass."""
    user_id, headers = make_user()
    calls = []
    real = assessment_routes.award_xp
    monkeypatch.setattr(assessment_routes, "award_xp", lambda *a, **k: (calls.append(1), real(*a, **k))[1])

    go(client, headers, assessment, right=False)
    assert calls == []

    for _ in range(3):  # attempts 2 and 3 fail too, then 4 passes: still no call
        go(client, headers, assessment, right=False)
    go(client, headers, assessment)
    assert calls == []


# --- nothing after the commit -----------------------------------------------------


def test_nothing_touches_the_database_after_the_commit(client, assessment, monkeypatch):
    user_id, headers = make_user()

    with PostCommitTripwire(monkeypatch) as tripwire:
        response = go(client, headers, assessment)

    assert tripwire.commits == 1 and tripwire.blocked_calls == []
    assert response.status_code == 200, response.text
    assert xp_of(response)["awarded"] == PASS_XP
    assert attempt_state(user_id)[0] == 1 and total_xp(user_id) == PASS_XP


def test_a_refresh_failure_after_a_successful_commit_is_not_an_error(client, assessment, monkeypatch):
    user_id, headers = make_user()

    def refresh_fails(self, *_args, **_kwargs):
        raise OperationalError("refresh", {}, Exception("connection lost"))

    monkeypatch.setattr(Session, "refresh", refresh_fails)
    response = go(client, headers, assessment)
    monkeypatch.undo()

    assert response.status_code == 200, response.text
    assert xp_of(response)["awarded"] == PASS_XP
    assert total_xp(user_id) == PASS_XP


# --- the busy learner lock: documented 55P03 handling ---------------------------------


def test_a_busy_lock_gives_a_clean_503_and_uses_up_no_attempt(client, assessment, monkeypatch, caplog):
    monkeypatch.setattr(xp, "XP_LOCK_TIMEOUT", "300ms")
    user_id, headers = make_user()
    add_legacy_attempts(user_id, assessment.id, 2)

    with HeldLock(user_id):
        with caplog.at_level(logging.WARNING):
            response = go(client, headers, assessment)

    assert response.status_code == 503
    assert response.json() == {"detail": progress_routes.XP_UNAVAILABLE_DETAIL}
    assert response.headers["retry-after"] == progress_routes.XP_RETRY_AFTER_SECONDS
    for secret in SECRETS:
        assert secret not in response.text
    assert "XP lock" in caplog.text
    assert attempt_state(user_id) == (2, 0, [])  # only the two legacy attempts

    # Retrying after the lock is free: the same attempt number is still there.
    block = xp_of(go(client, headers, assessment))
    assert block["attempt_number"] == 3 and block["awarded"] == PASS_XP


def test_an_unrelated_learner_is_not_held_up_by_someone_elses_lock(client, assessment, monkeypatch):
    monkeypatch.setattr(xp, "XP_LOCK_TIMEOUT", "300ms")
    busy_id, _ = make_user()
    _, other_headers = make_user()

    with HeldLock(busy_id):
        response = go(client, other_headers, assessment)

    assert xp_of(response)["awarded"] == PASS_XP


# --- lock order: only the learner lock, taken before the count -----------------------


def test_the_learner_is_locked_before_the_attempts_are_counted(client, assessment, monkeypatch):
    user_id, headers = make_user()
    real_lock = assessment_routes.lock_user_for_xp
    real_count = assessment_routes.next_attempt_number
    seen = {}

    def is_locked() -> bool:
        with SessionLocal() as other:
            try:
                other.execute(
                    text("SELECT id FROM users WHERE id = :u FOR UPDATE NOWAIT"), {"u": user_id}
                ).all()
                return False
            except OperationalError as error:
                assert getattr(error.orig, "sqlstate", None) == "55P03"
                return True
            finally:
                other.rollback()

    def lock_spy(db, uid):
        seen["locked_before_lock"] = is_locked()
        real_lock(db, uid)
        seen["locked_after_lock"] = is_locked()

    def count_spy(db, uid, aid):
        seen["locked_when_counting"] = is_locked()
        return real_count(db, uid, aid)

    monkeypatch.setattr(assessment_routes, "lock_user_for_xp", lock_spy)
    monkeypatch.setattr(assessment_routes, "next_attempt_number", count_spy)

    assert go(client, headers, assessment).status_code == 200
    assert seen == {
        "locked_before_lock": False,
        "locked_after_lock": True,
        "locked_when_counting": True,
    }


def test_a_submission_takes_no_lesson_progress_lock(client, assessment, monkeypatch):
    """Lock order is lesson progress first, then the learner. A submission takes
    only the learner lock, so it can wait on a lesson request but never close a
    cycle with one. Prove it holds no progress-table row lock while it runs."""
    user_id, headers = make_user()
    lesson = lesson_ids()[0]
    start(client, headers, lesson)
    real_count = assessment_routes.next_attempt_number
    seen = {}

    def count_spy(db, uid, aid):
        with SessionLocal() as other:
            try:
                other.execute(
                    text("SELECT id FROM lesson_progress WHERE user_id = :u FOR UPDATE NOWAIT"),
                    {"u": user_id},
                ).all()
                seen["progress_free"] = True
            except OperationalError:
                seen["progress_free"] = False
            finally:
                other.rollback()
        return real_count(db, uid, aid)

    monkeypatch.setattr(assessment_routes, "next_attempt_number", count_spy)

    assert go(client, headers, assessment).status_code == 200
    assert seen == {"progress_free": True}


# --- concurrency ----------------------------------------------------------------


def results_ok(results) -> list[dict]:
    assert all(not isinstance(r, BaseException) for r in results), results
    assert [r.status_code for r in results] == [200] * len(results), [
        (r.status_code, r.text) for r in results
    ]
    return [r.json() for r in results]


def assert_totals_follow_attempt_order(bodies) -> None:
    """Attempts take turns, so attempt n starts from the total that attempts
    1..n-1 left behind. Every request must report that exact total: those
    before the paying attempt see 0, the paying one and all later ones see the
    paid amount. (Only true if the total is read AFTER taking the lock.)"""
    ordered = sorted((b["xp"] for b in bodies), key=lambda x: x["attempt_number"])
    running = 0
    for info in ordered:
        assert info["total_xp"] - info["awarded"] == running, ordered
        running = info["total_xp"]


def test_parallel_submissions_get_distinct_attempt_numbers_and_one_payment(client, assessment):
    for _ in range(3):
        user_id, headers = make_user()

        bodies = results_ok(run_in_threads(8, lambda c, i: go(c, headers, assessment)))

        numbers = sorted(b["xp"]["attempt_number"] for b in bodies)
        assert numbers == list(range(1, 9))  # no duplicates, no gaps
        assert sum(1 for b in bodies if b["xp"]["xp_eligible"]) == 3
        assert sum(b["xp"]["awarded"] for b in bodies) == PASS_XP
        paying = [b["xp"] for b in bodies if b["xp"]["awarded"]]
        assert len(paying) == 1 and paying[0]["attempt_number"] <= 3
        assert attempt_count(user_id, assessment.id) == 8
        assert ledger(user_id) == [("assessment", PASS_XP, assessment.id)]
        assert_totals_follow_attempt_order(bodies)
        # Attempts reported as eligible are exactly the three first numbers.
        assert sorted(b["xp"]["attempt_number"] for b in bodies if b["xp"]["xp_eligible"]) == [1, 2, 3]


def test_parallel_mixed_results_pay_if_and_only_if_an_eligible_attempt_passed(client, assessment):
    for _ in range(3):
        user_id, headers = make_user()

        bodies = results_ok(
            run_in_threads(9, lambda c, i: go(c, headers, assessment, right=(i % 3 == 0)))
        )

        numbers = sorted(b["xp"]["attempt_number"] for b in bodies)
        assert numbers == list(range(1, 10))
        passed_in_window = [b for b in bodies if b["passed"] and b["xp"]["attempt_number"] <= 3]
        paid = sum(b["xp"]["awarded"] for b in bodies)
        assert paid == (PASS_XP if passed_in_window else 0)
        assert total_xp(user_id) == paid
        assert all(b["xp"]["awarded"] == 0 for b in bodies if not b["passed"])
        assert all(b["xp"]["awarded"] == 0 for b in bodies if b["xp"]["attempt_number"] > 3)
        assert_totals_follow_attempt_order(bodies)


def test_parallel_submissions_of_two_assessments_are_each_paid_once(client, assessment, other_assessment):
    user_id, headers = make_user()
    targets = [assessment, other_assessment]

    bodies = results_ok(run_in_threads(8, lambda c, i: go(c, headers, targets[i % 2])))

    for target in targets:
        mine = [b for b in bodies if b["assessment_id"] == str(target.id)]
        assert sorted(b["xp"]["attempt_number"] for b in mine) == [1, 2, 3, 4]
        assert sum(b["xp"]["awarded"] for b in mine) == PASS_XP
    assert total_xp(user_id) == 2 * PASS_XP
    assert {s for _, _, s in ledger(user_id)} == {assessment.id, other_assessment.id}


def test_two_learners_submitting_at_once_do_not_affect_each_other(client, assessment):
    users = [make_user(), make_user()]

    bodies = results_ok(run_in_threads(10, lambda c, i: go(c, users[i % 2][1], assessment)))

    for index, (user_id, _) in enumerate(users):
        mine = [b for b in bodies if b["attempt_id"] in attempt_ids(user_id)]
        assert sorted(b["xp"]["attempt_number"] for b in mine) == [1, 2, 3, 4, 5]
        assert ledger(user_id) == [("assessment", PASS_XP, assessment.id)]


def attempt_ids(user_id) -> set[str]:
    with SessionLocal() as db:
        return {
            str(i)
            for i in db.scalars(select(AssessmentAttempt.id).where(AssessmentAttempt.user_id == user_id))
        }


def test_a_mixed_workload_for_one_learner_has_no_errors_or_deadlocks(client, assessment):
    """Assessment submissions alongside lesson completions and XP reads."""
    lessons = lesson_ids()
    user_id, headers = make_user()
    start(client, headers, lessons[0])
    blocks = blocks_of(lessons[0])

    def work(c, i):
        kind = i % 4
        if kind == 0:
            return go(c, headers, assessment)
        if kind == 1:
            block = blocks[(i // 4) % len(blocks)]
            answer = None if block.is_text else block.correct_answer
            return complete(c, headers, lessons[0], block.id, answer)
        if kind == 2:
            return c.get(f"{PROGRESS_API}/xp", headers=headers)
        return c.get(f"{PROGRESS_API}/xp/history", headers=headers)

    results = run_in_threads(32, work)

    assert all(not isinstance(r, BaseException) for r in results), results
    assert {r.status_code for r in results} == {200}, [
        (r.status_code, r.text) for r in results if r.status_code != 200
    ]
    assert attempt_count(user_id, assessment.id) == 8
    sources = [s for _, _, s in ledger(user_id)]
    assert len(sources) == len(set(sources))  # every source paid at most once
    assert (("assessment", PASS_XP, assessment.id)) in ledger(user_id)


# --- other views agree ----------------------------------------------------------------


def test_the_xp_summary_and_history_show_the_assessment_award(client, assessment):
    user_id, headers = make_user()
    go(client, headers, assessment)

    summary = client.get(f"{PROGRESS_API}/xp", headers=headers).json()
    history = client.get(f"{PROGRESS_API}/xp/history", headers=headers).json()

    assert summary["total_xp"] == PASS_XP
    assert [(a["source_type"], a["amount"]) for a in history["awards"]] == [("assessment", PASS_XP)]


def test_the_attempt_history_route_is_unchanged_by_xp(client, assessment):
    user_id, headers = make_user()
    go(client, headers, assessment, right=False)
    go(client, headers, assessment)

    response = client.get("/api/v1/assessments/my-attempts", headers=headers)

    assert response.status_code == 200
    assert response.json()["total_attempts"] == 2
    assert "xp" not in response.text
