"""XP paid by POST /progress/lessons/{lesson}/activities/{block}/complete.

Against a real migrated *_test database (marker ``db``); ``clean_db`` empties it
before and after every test. Rules under test:

* a first completion pays the reward the BACKEND picks for that activity type;
* nothing a client sends can change the amount, and repeats never pay again;
* the progress change and the award commit or roll back together;
* parallel requests (same learner, same or different lessons) pay each source
  exactly once and never deadlock;
* if the learner's XP lock is busy for too long the request is rolled back and
  answered with the clean retryable 503.
"""

import logging
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.api.routes import progress as progress_routes
from app.db.session import SessionLocal
from app.main import app
from app.models.progress import (
    LessonActivityProgress,
    LessonProgress,
    LessonProgressStatus,
)
from app.models.xp import XpAward, XpSourceType
from app.schemas.xp import XpAwardInfo
from app.services import xp
from app.services.seed_all import seed_all
from app.services.xp import lock_user_for_xp
from progress_helpers import (
    API,
    blocks_of,
    complete,
    lesson_ids,
    make_user,
    run_in_threads,
    start,
)

pytestmark = pytest.mark.db

TEXT, QUESTION, LESSON = 5, 10, 25


@pytest.fixture
def client(clean_db):
    seed_all()
    return TestClient(app)


@pytest.fixture
def lesson(client):
    return lesson_ids()[0]


def pay_for(block) -> int:
    return TEXT if block.is_text else QUESTION


def submit(client, headers, lesson_id, block, correct: bool = True):
    """Complete a block the right way for its type."""
    answer = None if block.is_text else (block.correct_answer if correct else block.wrong_answer)
    return complete(client, headers, lesson_id, block.id, answer)


def ledger(user_id=None) -> list[tuple]:
    """(source type, amount, source id) of every award, oldest first."""
    with SessionLocal() as db:
        statement = select(XpAward.source_type, XpAward.amount, XpAward.source_id).order_by(
            XpAward.created_at, XpAward.id
        )
        if user_id is not None:
            statement = statement.where(XpAward.user_id == user_id)
        return [(t.value, a, s) for t, a, s in db.execute(statement)]


def total_xp(user_id) -> int:
    with SessionLocal() as db:
        return int(
            db.scalar(
                select(func.coalesce(func.sum(XpAward.amount), 0)).where(XpAward.user_id == user_id)
            )
        )


def lesson_state(user_id, lesson_id) -> dict:
    with SessionLocal() as db:
        row = db.scalar(
            select(LessonProgress).where(
                LessonProgress.user_id == user_id, LessonProgress.lesson_id == lesson_id
            )
        )
        done = db.scalar(
            select(func.count())
            .select_from(LessonActivityProgress)
            .where(
                LessonActivityProgress.lesson_progress_id == row.id,
                LessonActivityProgress.is_completed.is_(True),
            )
        )
        attempts = db.scalar(
            select(func.coalesce(func.sum(LessonActivityProgress.attempts_count), 0)).where(
                LessonActivityProgress.lesson_progress_id == row.id
            )
        )
        return {
            "status": row.status,
            "percentage": row.completion_percentage,
            "completed_at": row.completed_at,
            "last_activity_at": row.last_activity_at,
            "activities_done": done,
            "attempts": attempts,
        }


def reset_progress_state(user_id, lesson_id) -> None:
    """Pretend the progress rows were reset (for example, content was edited).

    Used to prove the LEDGER, not the progress state, is what stops a second
    payment: the state says "not done" again, yet nothing is paid twice.
    """
    with SessionLocal() as db:
        progress = db.scalar(
            select(LessonProgress).where(
                LessonProgress.user_id == user_id, LessonProgress.lesson_id == lesson_id
            )
        )
        db.execute(
            update(LessonActivityProgress)
            .where(LessonActivityProgress.lesson_progress_id == progress.id)
            .values(is_completed=False, completed_at=None, attempts_count=0)
        )
        progress.status = LessonProgressStatus.IN_PROGRESS
        progress.completion_percentage = 0
        progress.completed_at = None
        db.commit()


def give_xp(user_id, amount: int) -> None:
    """Put some earlier XP in the ledger (a different, unrelated source)."""
    with SessionLocal() as db:
        db.add(
            XpAward(
                user_id=user_id,
                source_type=XpSourceType.LESSON,
                source_id=uuid.uuid4(),
                amount=amount,
                created_at=datetime.now(timezone.utc) - timedelta(days=3),
            )
        )
        db.commit()


# --- first completion: the backend decides the reward ------------------------


def test_first_text_completion_pays_the_text_reward(client, lesson):
    user_id, headers = make_user()
    start(client, headers, lesson)
    block = next(b for b in blocks_of(lesson) if b.is_text)

    response = submit(client, headers, lesson, block)

    assert response.status_code == 200
    assert response.json()["xp"] == {
        "awarded": 5,
        "awards": [{"source_type": "activity", "amount": 5}],
        "total_xp": 5,
        "level_before": 1,
        "level_after": 1,
        "leveled_up": False,
    }
    assert ledger(user_id) == [("activity", 5, block.id)]


def test_a_correct_multiple_choice_answer_pays_the_question_reward(client, lesson):
    user_id, headers = make_user()
    start(client, headers, lesson)
    question = next(b for b in blocks_of(lesson) if not b.is_text)

    body = submit(client, headers, lesson, question).json()

    assert (body["is_correct"], body["xp"]["awarded"], body["xp"]["total_xp"]) == (True, 10, 10)
    assert ledger(user_id) == [("activity", 10, question.id)]


def test_wrong_answers_pay_nothing_and_a_later_right_answer_pays_once(client, lesson):
    user_id, headers = make_user()
    start(client, headers, lesson)
    question = next(b for b in blocks_of(lesson) if not b.is_text)

    for _ in range(3):
        wrong = submit(client, headers, lesson, question, correct=False).json()
        assert wrong["xp"] == {
            "awarded": 0,
            "awards": [],
            "total_xp": 0,
            "level_before": 1,
            "level_after": 1,
            "leveled_up": False,
        }
    assert ledger(user_id) == []

    right = submit(client, headers, lesson, question).json()
    assert right["xp"]["awarded"] == 10 and right["attempts_count"] == 4
    assert ledger(user_id) == [("activity", 10, question.id)]


def test_finishing_a_lesson_pays_each_activity_and_the_lesson_once(client, lesson):
    user_id, headers = make_user()
    start(client, headers, lesson)
    blocks = blocks_of(lesson)
    last = None

    for block in blocks:
        last = submit(client, headers, lesson, block)

    expected_total = sum(pay_for(b) for b in blocks) + LESSON
    body = last.json()
    assert body["lesson_status"] == "completed"
    # The finishing request pays the activity AND the lesson, in that order.
    assert body["xp"]["awards"] == [
        {"source_type": "activity", "amount": pay_for(blocks[-1])},
        {"source_type": "lesson", "amount": LESSON},
    ]
    assert body["xp"]["total_xp"] == expected_total
    assert [(t, a) for t, a, _ in ledger(user_id)] == [
        *[("activity", pay_for(b)) for b in blocks],
        ("lesson", LESSON),
    ]
    assert ledger(user_id)[-1][2] == lesson  # keyed on the lesson itself


def test_the_response_reports_a_level_up_when_the_award_crosses_a_threshold(client, lesson):
    user_id, headers = make_user()
    give_xp(user_id, 98)  # 2 XP short of level 2 (100)
    start(client, headers, lesson)
    block = next(b for b in blocks_of(lesson) if b.is_text)

    xp_block = submit(client, headers, lesson, block).json()["xp"]

    assert (xp_block["level_before"], xp_block["level_after"], xp_block["leveled_up"]) == (1, 2, True)
    assert xp_block["total_xp"] == 103


# --- repeats and the ledger as the authority ----------------------------------


@pytest.mark.parametrize("which", ["text", "question"])
def test_repeating_a_completion_never_pays_again(client, lesson, which):
    user_id, headers = make_user()
    start(client, headers, lesson)
    block = next(b for b in blocks_of(lesson) if b.is_text == (which == "text"))
    first = submit(client, headers, lesson, block).json()
    assert first["xp"]["awarded"] == pay_for(block)

    for _ in range(5):
        again = submit(client, headers, lesson, block)
        assert again.status_code == 200
        assert again.json()["xp"] == {
            "awarded": 0,
            "awards": [],
            "total_xp": pay_for(block),
            "level_before": 1,
            "level_after": 1,
            "leveled_up": False,
        }

    assert ledger(user_id) == [("activity", pay_for(block), block.id)]


def test_a_wrong_answer_after_completion_pays_and_takes_nothing(client, lesson):
    user_id, headers = make_user()
    start(client, headers, lesson)
    question = next(b for b in blocks_of(lesson) if not b.is_text)
    submit(client, headers, lesson, question)

    body = submit(client, headers, lesson, question, correct=False).json()

    assert body["xp"]["awarded"] == 0 and body["xp"]["total_xp"] == 10
    assert ledger(user_id) == [("activity", 10, question.id)]


def test_repeating_after_the_whole_lesson_is_done_pays_nothing_more(client, lesson):
    user_id, headers = make_user()
    start(client, headers, lesson)
    blocks = blocks_of(lesson)
    for block in blocks:
        submit(client, headers, lesson, block)
    total = total_xp(user_id)

    for block in blocks:
        again = submit(client, headers, lesson, block).json()
        assert again["xp"]["awarded"] == 0 and again["xp"]["total_xp"] == total
        assert again["lesson_status"] == "completed"

    assert total_xp(user_id) == total


def test_the_ledger_stops_double_payment_even_if_progress_is_reset(client, lesson):
    """If progress ever says "not done" again (content edited, a data fix), the
    learner redoes the work but is not paid for it a second time."""
    user_id, headers = make_user()
    start(client, headers, lesson)
    blocks = blocks_of(lesson)
    for block in blocks:
        submit(client, headers, lesson, block)
    before = ledger(user_id)

    reset_progress_state(user_id, lesson)
    assert lesson_state(user_id, lesson)["activities_done"] == 0

    for block in blocks:
        redo = submit(client, headers, lesson, block).json()
        assert redo["is_completed"] is True  # the work counts again...
        assert redo["xp"]["awarded"] == 0  # ...but pays nothing
    assert lesson_state(user_id, lesson)["status"] == LessonProgressStatus.COMPLETED
    assert ledger(user_id) == before


def test_xp_is_per_learner(client, lesson):
    first, first_headers = make_user()
    second, second_headers = make_user()
    block = next(b for b in blocks_of(lesson) if b.is_text)
    for headers in (first_headers, second_headers):
        start(client, headers, lesson)
        assert submit(client, headers, lesson, block).json()["xp"]["awarded"] == 5

    assert ledger(first) == ledger(second) == [("activity", 5, block.id)]


# --- the client cannot influence the amount ----------------------------------


@pytest.mark.parametrize("field", ["xp", "amount", "awarded", "reward", "source_type", "total_xp"])
def test_amounts_sent_in_the_body_are_rejected_and_nothing_changes(client, lesson, field):
    user_id, headers = make_user()
    start(client, headers, lesson)
    block = next(b for b in blocks_of(lesson) if b.is_text)

    response = complete(client, headers, lesson, block.id, **{field: 9999})

    assert response.status_code == 422
    assert ledger(user_id) == []
    assert lesson_state(user_id, lesson)["activities_done"] == 0


def test_amounts_in_the_url_or_headers_are_ignored(client, lesson):
    user_id, headers = make_user()
    start(client, headers, lesson)
    block = next(b for b in blocks_of(lesson) if b.is_text)

    response = client.post(
        f"{API}/lessons/{lesson}/activities/{block.id}/complete"
        f"?xp=9999&amount=9999&reward=lesson&user_id={uuid.uuid4()}",
        json={},
        headers={**headers, "X-XP": "9999", "X-Amount": "9999"},
    )

    assert response.status_code == 200
    assert response.json()["xp"]["awarded"] == 5
    assert ledger(user_id) == [("activity", 5, block.id)]


def test_the_reward_comes_from_the_stored_activity_type_not_the_request(client, lesson):
    """A text activity pays 5 and a question pays 10, whatever is sent."""
    user_id, headers = make_user()
    start(client, headers, lesson)
    blocks = blocks_of(lesson)
    text_block = next(b for b in blocks if b.is_text)
    question = next(b for b in blocks if not b.is_text)

    assert complete(client, headers, lesson, text_block.id, "a made-up answer").status_code == 422
    assert complete(client, headers, lesson, question.id, "not an option").status_code == 422
    assert ledger(user_id) == []

    submit(client, headers, lesson, text_block)
    submit(client, headers, lesson, question)
    assert [(a) for _, a, _ in ledger(user_id)] == [5, 10]


# --- response compatibility ---------------------------------------------------


def test_the_old_fields_are_unchanged_and_xp_is_added(client, lesson):
    _, headers = make_user()
    start(client, headers, lesson)
    block = next(b for b in blocks_of(lesson) if b.is_text)

    body = submit(client, headers, lesson, block).json()

    assert set(body) == {
        "activity_id",
        "is_correct",
        "is_completed",
        "attempts_count",
        "explanation",
        "lesson_completion_percentage",
        "lesson_status",
        "xp",
    }
    assert body["activity_id"] == str(block.id)
    assert body["is_correct"] is None and body["is_completed"] is True
    assert body["attempts_count"] == 0 and body["explanation"] is None
    assert body["lesson_completion_percentage"] == 33
    assert body["lesson_status"] == "in_progress"
    assert set(body["xp"]) == set(XpAwardInfo.model_fields)
    XpAwardInfo(**body["xp"])  # parses against the approved schema


def test_xp_is_present_even_when_nothing_was_paid(client, lesson):
    _, headers = make_user()
    start(client, headers, lesson)
    question = next(b for b in blocks_of(lesson) if not b.is_text)

    body = submit(client, headers, lesson, question, correct=False).json()

    assert body["xp"]["awarded"] == 0 and body["xp"]["awards"] == []


def test_other_routes_are_unchanged_by_xp(client, lesson):
    """start_lesson's response and the progress summary keep their shapes."""
    _, headers = make_user()
    started = start(client, headers, lesson).json()
    summary = client.get(f"{API}/summary", headers=headers).json()

    assert "xp" not in started
    assert set(summary) == {
        "total_lessons",
        "not_started",
        "in_progress",
        "completed",
        "average_completion_percentage",
    }


# --- atomicity ----------------------------------------------------------------


def finishing_setup(client, lesson):
    """A learner one activity short of finishing the lesson."""
    user_id, headers = make_user()
    start(client, headers, lesson)
    blocks = blocks_of(lesson)
    for block in blocks[:-1]:
        submit(client, headers, lesson, block)
    return user_id, headers, blocks[-1], ledger(user_id), lesson_state(user_id, lesson)


@pytest.mark.parametrize(
    "error, status_code",
    [
        (OperationalError("stmt", {}, Exception("connection lost")), 503),
        (IntegrityError("stmt", {}, Exception("duplicate key")), 500),
    ],
)
def test_a_failure_after_the_activity_award_rolls_everything_back(
    client, lesson, monkeypatch, error, status_code
):
    """The activity award was already inserted when the lesson award fails.
    Neither it, nor the activity, nor the lesson completion may survive."""
    user_id, headers, last_block, ledger_before, state_before = finishing_setup(client, lesson)
    real = progress_routes.award_xp
    calls = []

    def fail_on_the_lesson_award(db, uid, reward, source_id):
        calls.append(reward)
        if reward is xp.XpReward.LESSON_COMPLETE:
            raise error
        return real(db, uid, reward, source_id)

    monkeypatch.setattr(progress_routes, "award_xp", fail_on_the_lesson_award)
    response = submit(client, headers, lesson, last_block)

    assert len(calls) == 2  # the activity award did run before the failure
    assert response.status_code == status_code
    assert ledger(user_id) == ledger_before
    assert lesson_state(user_id, lesson) == state_before

    # Nothing is stuck: the same request succeeds once the fault is gone.
    monkeypatch.setattr(progress_routes, "award_xp", real)
    retry = submit(client, headers, lesson, last_block)
    assert retry.status_code == 200
    assert retry.json()["xp"]["awarded"] == pay_for(last_block) + LESSON
    assert total_xp(user_id) == sum(a for _, a, _ in ledger_before) + pay_for(last_block) + LESSON


def test_a_failure_at_commit_time_keeps_neither_progress_nor_xp(client, lesson, monkeypatch):
    user_id, headers, last_block, ledger_before, state_before = finishing_setup(client, lesson)
    real_commit = Session.commit

    def failing_commit(self):
        raise OperationalError("COMMIT", {}, Exception("server closed the connection"))

    with monkeypatch.context() as patched:
        patched.setattr(Session, "commit", failing_commit)
        response = submit(client, headers, lesson, last_block)

    assert Session.commit is real_commit
    assert response.status_code == 503
    assert ledger(user_id) == ledger_before
    assert lesson_state(user_id, lesson) == state_before


def test_a_bug_after_the_award_still_rolls_back(client, lesson, monkeypatch):
    user_id, headers, last_block, ledger_before, state_before = finishing_setup(client, lesson)

    def explode(*_args, **_kwargs):
        raise RuntimeError("boom with internal detail")

    monkeypatch.setattr(progress_routes, "award_info", explode)  # runs after the awards
    failing = TestClient(app, raise_server_exceptions=False)

    response = submit(failing, headers, lesson, last_block)

    assert response.status_code == 500
    assert "internal detail" not in response.text
    assert ledger(user_id) == ledger_before
    assert lesson_state(user_id, lesson) == state_before


def test_a_rejected_request_leaves_no_xp_behind(client, lesson):
    user_id, headers = make_user()
    start(client, headers, lesson)
    block = next(b for b in blocks_of(lesson) if b.is_text)

    assert complete(client, headers, lesson, block.id, "text takes no answer").status_code == 422

    assert ledger(user_id) == []


# --- the 10-second XP lock: documented 55P03 handling --------------------------

SECRETS = ("55P03", "lock_not_available", "SELECT", "xp_awards", "users", "psycopg", "Traceback")


class HeldLock:
    """Hold a learner's XP lock in another connection until released."""

    def __init__(self, user_id):
        self.user_id = user_id
        self.holding, self.release = threading.Event(), threading.Event()

    def __enter__(self):
        def hold():
            with SessionLocal() as db:
                lock_user_for_xp(db, self.user_id)
                self.holding.set()
                self.release.wait(30)
                db.commit()

        self.thread = threading.Thread(target=hold)
        self.thread.start()
        assert self.holding.wait(15)
        return self

    def __exit__(self, *_exc):
        self.release.set()
        self.thread.join(30)


def test_a_busy_xp_lock_gives_a_clean_503_and_nothing_is_saved(client, lesson, monkeypatch, caplog):
    monkeypatch.setattr(xp, "XP_LOCK_TIMEOUT", "300ms")
    user_id, headers = make_user()
    start(client, headers, lesson)
    block = next(b for b in blocks_of(lesson) if b.is_text)
    state_before = lesson_state(user_id, lesson)

    with HeldLock(user_id):
        with caplog.at_level(logging.WARNING):
            response = submit(client, headers, lesson, block)

    assert response.status_code == 503
    assert response.json() == {"detail": progress_routes.XP_UNAVAILABLE_DETAIL}
    assert response.headers["retry-after"] == progress_routes.XP_RETRY_AFTER_SECONDS
    for secret in SECRETS:
        assert secret not in response.text
    assert "XP lock" in caplog.text  # the operator is told, the client is not
    # Rolled back: the activity is not marked done and nothing was paid.
    assert ledger(user_id) == []
    assert lesson_state(user_id, lesson) == state_before

    # Retrying after the lock is free works, and pays exactly once.
    retry = submit(client, headers, lesson, block)
    assert retry.status_code == 200 and retry.json()["xp"]["awarded"] == 5
    assert submit(client, headers, lesson, block).json()["xp"]["awarded"] == 0
    assert ledger(user_id) == [("activity", 5, block.id)]


def test_requests_that_pay_nothing_never_wait_for_the_xp_lock(client, lesson):
    """Repeats and wrong answers take no user lock, so a busy lock cannot stall
    a learner who is only re-reading or retrying a question."""
    user_id, headers = make_user()
    start(client, headers, lesson)
    block = next(b for b in blocks_of(lesson) if b.is_text)
    question = next(b for b in blocks_of(lesson) if not b.is_text)
    submit(client, headers, lesson, block)

    with HeldLock(user_id):
        started = time.monotonic()
        repeat = submit(client, headers, lesson, block)
        wrong = submit(client, headers, lesson, question, correct=False)
        elapsed = time.monotonic() - started

    assert repeat.status_code == wrong.status_code == 200
    assert repeat.json()["xp"]["awarded"] == wrong.json()["xp"]["awarded"] == 0
    assert elapsed < 5


def test_an_unrelated_learner_is_not_held_up_by_someone_elses_lock(client, lesson):
    busy, _ = make_user()
    other, other_headers = make_user()
    start(client, other_headers, lesson)
    block = next(b for b in blocks_of(lesson) if b.is_text)

    with HeldLock(busy):
        started = time.monotonic()
        response = submit(client, other_headers, lesson, block)
        elapsed = time.monotonic() - started

    assert response.status_code == 200 and response.json()["xp"]["awarded"] == 5
    assert elapsed < 5


# --- concurrency ---------------------------------------------------------------


def results_ok(results) -> list:
    assert all(not isinstance(r, BaseException) for r in results), results
    assert [r.status_code for r in results] == [200] * len(results), [
        (r.status_code, r.text) for r in results
    ]
    return [r.json() for r in results]


@pytest.mark.parametrize("which", ["text", "question"])
def test_parallel_duplicate_completions_pay_exactly_once(client, lesson, which):
    for _ in range(3):
        user_id, headers = make_user()
        start(client, headers, lesson)
        block = next(b for b in blocks_of(lesson) if b.is_text == (which == "text"))

        bodies = results_ok(run_in_threads(8, lambda c, i: submit(c, headers, lesson, block)))

        assert sum(b["xp"]["awarded"] for b in bodies) == pay_for(block)
        assert len([b for b in bodies if b["xp"]["awarded"]]) == 1
        assert ledger(user_id) == [("activity", pay_for(block), block.id)]
        assert lesson_state(user_id, lesson)["activities_done"] == 1


def test_parallel_completion_of_every_activity_pays_each_source_once(client, lesson):
    for _ in range(3):
        user_id, headers = make_user()
        start(client, headers, lesson)
        blocks = blocks_of(lesson)
        # Three requests per block, all at once.
        jobs = [blocks[i % len(blocks)] for i in range(len(blocks) * 3)]

        bodies = results_ok(
            run_in_threads(len(jobs), lambda c, i: submit(c, headers, lesson, jobs[i]))
        )

        expected = sum(pay_for(b) for b in blocks) + LESSON
        assert sum(b["xp"]["awarded"] for b in bodies) == expected
        assert total_xp(user_id) == expected
        assert sorted(a for _, a, _ in ledger(user_id)) == sorted(
            [pay_for(b) for b in blocks] + [LESSON]
        )
        assert lesson_state(user_id, lesson)["status"] == LessonProgressStatus.COMPLETED
        # The totals reported to the requests that paid form one running sum:
        # each started exactly where the previous paying request ended. This
        # only holds if each request read its starting total AFTER taking the
        # learner's lock.
        paying = sorted((b["xp"] for b in bodies if b["xp"]["awarded"]), key=lambda x: x["total_xp"])
        running = 0
        for info in paying:
            assert info["total_xp"] - info["awarded"] == running, paying
            running = info["total_xp"]
        assert running == expected
        # The lesson reward was reported by exactly one of the requests.
        lesson_reports = [
            a for b in bodies for a in b["xp"]["awards"] if a["source_type"] == "lesson"
        ]
        assert len(lesson_reports) == 1


def test_one_learner_finishing_every_lesson_at_once_never_deadlocks(client):
    """Different lessons lock different progress rows, then all want the same
    user row. Agreed order (progress, then user) means they queue; none may be
    chosen as a deadlock victim (which would surface as a 503)."""
    lessons = lesson_ids()
    for _ in range(2):
        user_id, headers = make_user()
        for lesson_id in lessons:
            assert start(client, headers, lesson_id).status_code == 200
        jobs = [(lesson_id, block) for lesson_id in lessons for block in blocks_of(lesson_id)]

        bodies = results_ok(
            run_in_threads(len(jobs), lambda c, i: submit(c, headers, jobs[i][0], jobs[i][1]))
        )

        per_lesson = sum(pay_for(b) for b in blocks_of(lessons[0])) + LESSON
        assert total_xp(user_id) == per_lesson * len(lessons)
        assert sum(b["xp"]["awarded"] for b in bodies) == per_lesson * len(lessons)


def test_a_mixed_workload_for_one_learner_has_no_errors(client):
    """Completions, new lesson starts, XP reads and history reads all at once."""
    lessons = lesson_ids()
    user_id, headers = make_user()
    for lesson_id in lessons[:3]:
        start(client, headers, lesson_id)
    completions = [(lid, b) for lid in lessons[:3] for b in blocks_of(lid)]

    def work(c, i):
        kind = i % 4
        if kind == 0:
            lesson_id, block = completions[(i // 4) % len(completions)]
            return submit(c, headers, lesson_id, block)
        if kind == 1:
            return start(c, headers, lessons[3 + (i // 4) % (len(lessons) - 3)])
        if kind == 2:
            return c.get(f"{API}/xp", headers=headers)
        return c.get(f"{API}/xp/history", headers=headers)

    results = run_in_threads(36, work)

    assert all(not isinstance(r, BaseException) for r in results), results
    assert {r.status_code for r in results} == {200}, [
        (r.status_code, r.text) for r in results if r.status_code != 200
    ]
    # Every one of the nine completions ran once, so all three lessons are
    # finished and each source is paid exactly once.
    per_lesson = sum(pay_for(b) for b in blocks_of(lessons[0])) + LESSON
    assert total_xp(user_id) == per_lesson * 3
    paid_sources = [s for _, _, s in ledger(user_id)]
    assert len(paid_sources) == len(set(paid_sources))


def test_two_learners_completing_the_same_activity_are_each_paid_once(client, lesson):
    users = [make_user() for _ in range(2)]
    for _, headers in users:
        start(client, headers, lesson)
    block = next(b for b in blocks_of(lesson) if b.is_text)

    results = results_ok(
        run_in_threads(8, lambda c, i: submit(c, users[i % 2][1], lesson, block))
    )

    assert sum(b["xp"]["awarded"] for b in results) == 10
    assert ledger(users[0][0]) == ledger(users[1][0]) == [("activity", 5, block.id)]


# --- lock order, and no payment for old work -----------------------------------


def test_the_progress_row_is_locked_before_the_user_row(client, lesson, monkeypatch):
    """The agreed order is: lesson progress first, then the user. Watch the
    moment the user lock is requested from a second connection: the progress
    row must already be held and the user row must not be."""
    user_id, headers = make_user()
    start(client, headers, lesson)
    block = next(b for b in blocks_of(lesson) if b.is_text)
    real = progress_routes.lock_user_for_xp
    seen = {}

    def is_locked(statement: str) -> bool:
        with SessionLocal() as other:
            try:
                other.execute(
                    text(statement + " FOR UPDATE NOWAIT"), {"u": user_id, "l": lesson}
                ).all()
                return False
            except OperationalError as error:
                assert getattr(error.orig, "sqlstate", None) == "55P03"
                return True
            finally:
                other.rollback()

    def spy(db, uid):
        seen["progress_locked_first"] = is_locked(
            "SELECT id FROM lesson_progress WHERE user_id = :u AND lesson_id = :l"
        )
        seen["user_locked_first"] = is_locked("SELECT id FROM users WHERE id = :u")
        real(db, uid)
        seen["user_locked_after"] = is_locked("SELECT id FROM users WHERE id = :u")

    monkeypatch.setattr(progress_routes, "lock_user_for_xp", spy)
    assert submit(client, headers, lesson, block).status_code == 200

    assert seen == {
        "progress_locked_first": True,
        "user_locked_first": False,
        "user_locked_after": True,
    }


def test_finished_work_from_before_xp_is_not_paid_by_repeating_it(client, lesson):
    """No back-pay by the back door: only a completion made by THIS request
    can pay. (A one-off backfill, if wanted, is a separate, reviewed step.)"""
    user_id, headers = make_user()
    start(client, headers, lesson)
    blocks = blocks_of(lesson)
    for block in blocks:
        submit(client, headers, lesson, block)
    with SessionLocal() as db:  # make it look like work done before XP existed
        for award in db.scalars(select(XpAward).where(XpAward.user_id == user_id)):
            db.delete(award)
        db.commit()
    assert ledger(user_id) == []

    for block in blocks:
        again = submit(client, headers, lesson, block).json()
        assert again["xp"]["awarded"] == 0 and again["lesson_status"] == "completed"

    assert ledger(user_id) == []


def test_repeating_on_a_finished_lesson_never_waits_for_the_xp_lock(client, lesson):
    user_id, headers = make_user()
    start(client, headers, lesson)
    blocks = blocks_of(lesson)
    for block in blocks:
        submit(client, headers, lesson, block)

    with HeldLock(user_id):
        started = time.monotonic()
        responses = [submit(client, headers, lesson, block) for block in blocks]
        elapsed = time.monotonic() - started

    assert [r.status_code for r in responses] == [200] * len(blocks)
    assert elapsed < 5
