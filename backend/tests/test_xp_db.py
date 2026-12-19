"""XP awards and the XP summary, against a real database (a migrated *_test one).

Everything that matters about awards is a database guarantee (the unique key,
the row lock, the transaction), so these tests use real PostgreSQL and real
parallel connections. Mocks would prove nothing here.

The database is emptied before and after each test by the guarded ``clean_db``
fixture from conftest.py. Nothing in this file deletes rows itself.
"""

import threading
import time
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError, OperationalError

from app.db.session import SessionLocal
from app.models.assessment import Assessment
from app.models.learning import Lesson
from app.models.lesson_content import LessonContentBlock
from app.models.user import User
from app.models.xp import XpAward, XpSourceType
from app.services import xp
from app.services.seed_all import seed_all
from app.services.xp import (
    XpReward,
    award_xp,
    get_recent_awards,
    get_total_xp,
    get_xp_summary,
    lock_user_for_xp,
)

pytestmark = pytest.mark.db

IST = timezone(timedelta(hours=5, minutes=30))
FIXED_NOW = datetime(2026, 12, 12, 15, 0, tzinfo=IST)  # Saturday 3 pm IST


# --- helpers ----------------------------------------------------------------


def add_user(label: str = "learner") -> uuid.UUID:
    with SessionLocal() as db:
        user = User(
            email=f"{label}-{uuid.uuid4().hex[:8]}@example.com",
            full_name="XP Test Learner",
            password_hash="not-a-real-hash",
        )
        db.add(user)
        db.commit()
        return user.id


def add_award_at(
    user_id: uuid.UUID,
    created_at: datetime,
    amount: int = 10,
    source_type: XpSourceType = XpSourceType.ACTIVITY,
    source_id: uuid.UUID | None = None,
) -> None:
    """Insert a ledger row with a chosen time, to test days and streaks."""
    with SessionLocal() as db:
        db.add(
            XpAward(
                user_id=user_id,
                source_type=source_type,
                source_id=source_id or uuid.uuid4(),
                amount=amount,
                created_at=created_at,
            )
        )
        db.commit()


def count_awards(user_id: uuid.UUID | None = None) -> int:
    with SessionLocal() as db:
        statement = select(func.count()).select_from(XpAward)
        if user_id is not None:
            statement = statement.where(XpAward.user_id == user_id)
        return db.scalar(statement)


def pay(user_id, reward, source_id):
    """Award in its own transaction and commit, like a route would."""
    with SessionLocal() as db:
        result = award_xp(db, user_id, reward, source_id)
        db.commit()
        return result


def run_in_parallel(count: int, work):
    """Run ``work(i)`` in ``count`` threads that all start at the same moment."""
    barrier = threading.Barrier(count)
    results = [None] * count
    errors: list[BaseException] = []

    def worker(index: int):
        try:
            barrier.wait(timeout=10)
            results[index] = work(index)
        except BaseException as error:  # reported by the test, not swallowed
            errors.append(error)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert not errors, errors
    assert not any(thread.is_alive() for thread in threads)
    return results


def wait_until_a_session_is_waiting_for_a_lock(timeout: float = 5.0) -> None:
    """Block until the database itself reports a waiting lock request."""
    deadline = time.monotonic() + timeout
    with SessionLocal() as db:
        while time.monotonic() < deadline:
            waiting = db.scalar(
                text(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE datname = current_database() AND wait_event_type = 'Lock'"
                )
            )
            if waiting:
                return
            time.sleep(0.02)
    pytest.fail("no session ever waited for the lock")


# --- successful awards ------------------------------------------------------


@pytest.mark.parametrize(
    "reward, source_type, amount",
    [
        (XpReward.TEXT_ACTIVITY, XpSourceType.ACTIVITY, 5),
        (XpReward.MULTIPLE_CHOICE_ACTIVITY, XpSourceType.ACTIVITY, 10),
        (XpReward.LESSON_COMPLETE, XpSourceType.LESSON, 25),
        (XpReward.ASSESSMENT_FIRST_PASS, XpSourceType.ASSESSMENT, 50),
    ],
)
def test_each_reward_is_stored_with_its_fixed_source_type_and_amount(
    clean_db, reward, source_type, amount
):
    user_id, source_id = add_user(), uuid.uuid4()

    paid = pay(user_id, reward, source_id)

    assert paid is not None
    assert (paid.source_type, paid.amount) == (source_type, amount)
    with SessionLocal() as db:
        row = db.scalars(select(XpAward)).one()
    assert (row.user_id, row.source_type, row.source_id, row.amount) == (
        user_id,
        source_type,
        source_id,
        amount,
    )


def test_the_timestamp_comes_from_the_database_clock(clean_db):
    user_id = add_user()
    before = datetime.now(timezone.utc) - timedelta(seconds=5)

    pay(user_id, XpReward.TEXT_ACTIVITY, uuid.uuid4())

    with SessionLocal() as db:
        created_at = db.scalar(select(XpAward.created_at))
    assert created_at.tzinfo is not None
    assert before <= created_at <= datetime.now(timezone.utc) + timedelta(seconds=5)


def test_amounts_cannot_be_passed_in_only_rewards(clean_db):
    user_id = add_user()
    for not_a_reward in (50, "50", None, (XpSourceType.LESSON, 9999)):
        with SessionLocal() as db:
            with pytest.raises(TypeError):
                award_xp(db, user_id, not_a_reward, uuid.uuid4())
    with SessionLocal() as db:
        with pytest.raises(TypeError):
            award_xp(db, user_id, XpReward.LESSON_COMPLETE, "not-a-uuid")
    assert count_awards() == 0


def test_awarding_to_a_user_that_does_not_exist_writes_nothing(clean_db):
    with SessionLocal() as db:
        with pytest.raises(LookupError):
            award_xp(db, uuid.uuid4(), XpReward.LESSON_COMPLETE, uuid.uuid4())
        db.rollback()
    assert count_awards() == 0


# --- multiple sources and users ---------------------------------------------


def test_one_learner_can_be_paid_for_many_different_sources(clean_db):
    user_id = add_user()
    lesson_id = uuid.uuid4()

    results = [
        pay(user_id, XpReward.TEXT_ACTIVITY, uuid.uuid4()),
        pay(user_id, XpReward.TEXT_ACTIVITY, uuid.uuid4()),
        pay(user_id, XpReward.MULTIPLE_CHOICE_ACTIVITY, uuid.uuid4()),
        pay(user_id, XpReward.LESSON_COMPLETE, lesson_id),
        pay(user_id, XpReward.ASSESSMENT_FIRST_PASS, uuid.uuid4()),
    ]

    assert all(results)
    assert count_awards(user_id) == 5
    with SessionLocal() as db:
        assert get_total_xp(db, user_id) == 5 + 5 + 10 + 25 + 50


def test_the_same_id_can_be_paid_once_per_source_type(clean_db):
    # A block id and a lesson id are different things even if the uuids matched.
    user_id, shared = add_user(), uuid.uuid4()

    assert pay(user_id, XpReward.TEXT_ACTIVITY, shared) is not None
    assert pay(user_id, XpReward.LESSON_COMPLETE, shared) is not None
    assert pay(user_id, XpReward.ASSESSMENT_FIRST_PASS, shared) is not None
    assert count_awards(user_id) == 3


def test_two_learners_are_each_paid_for_the_same_source(clean_db):
    first, second, source_id = add_user("a"), add_user("b"), uuid.uuid4()

    assert pay(first, XpReward.LESSON_COMPLETE, source_id) is not None
    assert pay(second, XpReward.LESSON_COMPLETE, source_id) is not None
    assert count_awards(first) == count_awards(second) == 1


def test_an_award_may_outlive_the_content_that_earned_it(clean_db):
    # source_id has no foreign key, so a deleted lesson cannot erase XP.
    user_id = add_user()
    assert pay(user_id, XpReward.LESSON_COMPLETE, uuid.uuid4()) is not None
    assert count_awards(user_id) == 1


def test_deleting_a_user_removes_that_users_awards_only(clean_db):
    gone, kept = add_user("gone"), add_user("kept")
    pay(gone, XpReward.TEXT_ACTIVITY, uuid.uuid4())
    pay(kept, XpReward.TEXT_ACTIVITY, uuid.uuid4())

    with SessionLocal() as db:
        db.delete(db.get(User, gone))
        db.commit()

    assert count_awards(gone) == 0
    assert count_awards(kept) == 1


# --- duplicate awards -------------------------------------------------------


def test_a_second_award_for_the_same_source_pays_nothing(clean_db):
    user_id, source_id = add_user(), uuid.uuid4()

    first = pay(user_id, XpReward.LESSON_COMPLETE, source_id)
    second = pay(user_id, XpReward.LESSON_COMPLETE, source_id)

    assert first is not None and second is None
    assert count_awards(user_id) == 1
    with SessionLocal() as db:
        assert get_total_xp(db, user_id) == 25


def test_a_duplicate_with_a_different_reward_amount_still_pays_nothing(clean_db):
    # A block already paid as text must not pay again as multiple choice.
    user_id, block_id = add_user(), uuid.uuid4()

    assert pay(user_id, XpReward.TEXT_ACTIVITY, block_id) is not None
    assert pay(user_id, XpReward.MULTIPLE_CHOICE_ACTIVITY, block_id) is None
    with SessionLocal() as db:
        assert get_total_xp(db, user_id) == 5


def test_the_database_refuses_a_duplicate_even_without_the_python_code(clean_db):
    """The guarantee is a constraint, not just careful application logic."""
    user_id, source_id = add_user(), uuid.uuid4()
    pay(user_id, XpReward.LESSON_COMPLETE, source_id)

    with SessionLocal() as db:
        db.add(
            XpAward(
                user_id=user_id,
                source_type=XpSourceType.LESSON,
                source_id=source_id,
                amount=25,
            )
        )
        with pytest.raises(IntegrityError) as refused:
            db.commit()
        assert "uq_xp_awards_user_source" in str(refused.value)
        db.rollback()
    assert count_awards(user_id) == 1


@pytest.mark.parametrize("amount", [0, -5])
def test_the_database_refuses_an_award_that_is_not_positive(clean_db, amount):
    user_id = add_user()
    with SessionLocal() as db:
        db.add(
            XpAward(
                user_id=user_id,
                source_type=XpSourceType.ACTIVITY,
                source_id=uuid.uuid4(),
                amount=amount,
            )
        )
        with pytest.raises(IntegrityError) as refused:
            db.commit()
        assert "ck_xp_awards_amount_positive" in str(refused.value)
        db.rollback()
    assert count_awards() == 0


def test_the_database_refuses_an_unknown_source_type(clean_db):
    user_id = add_user()
    with SessionLocal() as db:
        with pytest.raises(IntegrityError):
            db.execute(
                text(
                    "INSERT INTO xp_awards (id, user_id, source_type, source_id, amount) "
                    "VALUES (:id, :user, 'bonus', :source, 5)"
                ),
                {"id": uuid.uuid4(), "user": user_id, "source": uuid.uuid4()},
            )
        db.rollback()
    assert count_awards() == 0


# --- concurrency ------------------------------------------------------------


def test_the_unique_key_alone_stops_parallel_duplicates(clean_db):
    """Eight connections insert the same award at once, with *no* lock.

    This proves the guarantee comes from the database constraint: exactly one
    insert creates a row and the rest do nothing, without any error.
    """
    user_id, source_id = add_user(), uuid.uuid4()

    def work(_):
        with SessionLocal() as db:
            created = xp._insert_award(db, user_id, XpReward.LESSON_COMPLETE, source_id)
            db.commit()
            return created

    results = run_in_parallel(8, work)

    assert results.count(True) == 1
    assert results.count(False) == 7
    assert count_awards(user_id) == 1


def test_award_xp_pays_exactly_once_under_parallel_duplicates(clean_db):
    user_id, source_id = add_user(), uuid.uuid4()

    def work(_):
        return pay(user_id, XpReward.MULTIPLE_CHOICE_ACTIVITY, source_id)

    results = run_in_parallel(8, work)

    paid = [r for r in results if r is not None]
    assert len(paid) == 1 and paid[0].amount == 10
    assert count_awards(user_id) == 1
    with SessionLocal() as db:
        assert get_total_xp(db, user_id) == 10


def test_parallel_awards_for_different_sources_are_all_kept(clean_db):
    user_id = add_user()
    sources = [uuid.uuid4() for _ in range(8)]

    results = run_in_parallel(
        8, lambda i: pay(user_id, XpReward.TEXT_ACTIVITY, sources[i])
    )

    assert all(results)
    assert count_awards(user_id) == 8
    with SessionLocal() as db:
        assert get_total_xp(db, user_id) == 8 * 5


def test_parallel_duplicates_for_two_learners_pay_each_once(clean_db):
    first, second, source_id = add_user("a"), add_user("b"), uuid.uuid4()

    def work(i):
        return pay(first if i % 2 == 0 else second, XpReward.LESSON_COMPLETE, source_id)

    results = run_in_parallel(8, work)

    assert len([r for r in results if r is not None]) == 2
    assert count_awards(first) == count_awards(second) == 1


def test_a_second_learner_request_waits_for_the_first_to_finish(clean_db):
    """The user-row lock makes one learner's XP writes take turns."""
    user_id = add_user()
    holding = threading.Event()
    release = threading.Event()
    second_done = threading.Event()
    problems: list[BaseException] = []

    def first_request():
        try:
            with SessionLocal() as db:
                lock_user_for_xp(db, user_id)
                holding.set()
                release.wait(15)
                db.commit()
        except BaseException as error:
            problems.append(error)
            holding.set()

    def second_request():
        try:
            holding.wait(15)
            pay(user_id, XpReward.TEXT_ACTIVITY, uuid.uuid4())
            second_done.set()
        except BaseException as error:
            problems.append(error)

    threads = [threading.Thread(target=first_request), threading.Thread(target=second_request)]
    for thread in threads:
        thread.start()

    holding.wait(15)
    wait_until_a_session_is_waiting_for_a_lock()
    assert not second_done.is_set(), "the second request did not wait for the lock"

    release.set()
    assert second_done.wait(15), "the second request never finished"
    for thread in threads:
        thread.join(15)
    assert not problems, problems
    assert count_awards(user_id) == 1


def test_award_xp_itself_makes_one_learners_requests_take_turns(clean_db):
    """Both sides use award_xp, so only award_xp's own lock can make them wait.

    (Inserting into xp_awards also takes a weak "key share" lock on the user
    row for the foreign key, but two of those do not block each other. Only
    the explicit FOR UPDATE does, and the attempt counter in a later step
    relies on it.)
    """
    user_id = add_user()
    holder_has_paid = threading.Event()
    release = threading.Event()
    second_done = threading.Event()
    problems: list[BaseException] = []

    def first_request():
        try:
            with SessionLocal() as db:
                award_xp(db, user_id, XpReward.LESSON_COMPLETE, uuid.uuid4())
                holder_has_paid.set()
                release.wait(15)
                db.commit()
        except BaseException as error:
            problems.append(error)
            holder_has_paid.set()

    def second_request():
        try:
            holder_has_paid.wait(15)
            pay(user_id, XpReward.TEXT_ACTIVITY, uuid.uuid4())
            second_done.set()
        except BaseException as error:
            problems.append(error)

    threads = [threading.Thread(target=first_request), threading.Thread(target=second_request)]
    for thread in threads:
        thread.start()

    holder_has_paid.wait(15)
    wait_until_a_session_is_waiting_for_a_lock()
    assert not second_done.is_set(), "award_xp did not wait for the learner's lock"

    release.set()
    assert second_done.wait(15), "the second request never finished"
    for thread in threads:
        thread.join(15)
    assert not problems, problems
    assert count_awards(user_id) == 2


def test_a_request_gives_up_cleanly_if_the_lock_is_held_too_long(clean_db, monkeypatch):
    monkeypatch.setattr(xp, "XP_LOCK_TIMEOUT", "300ms")
    user_id = add_user()
    holding, release = threading.Event(), threading.Event()

    def hold():
        with SessionLocal() as db:
            lock_user_for_xp(db, user_id)
            holding.set()
            release.wait(15)
            db.commit()

    holder = threading.Thread(target=hold)
    holder.start()
    assert holding.wait(15)
    try:
        with SessionLocal() as db:
            with pytest.raises(OperationalError) as timed_out:
                award_xp(db, user_id, XpReward.LESSON_COMPLETE, uuid.uuid4())
            assert getattr(timed_out.value.orig, "sqlstate", None) == "55P03"
            db.rollback()
    finally:
        release.set()
        holder.join(15)
    assert count_awards() == 0


# --- atomicity --------------------------------------------------------------


def test_award_xp_does_not_commit_by_itself(clean_db):
    user_id = add_user()
    with SessionLocal() as writer:
        assert award_xp(writer, user_id, XpReward.TEXT_ACTIVITY, uuid.uuid4())
        # Another connection cannot see the award until the writer commits.
        assert count_awards(user_id) == 0
        writer.commit()
    assert count_awards(user_id) == 1


def test_a_rollback_removes_the_award(clean_db):
    user_id = add_user()
    with SessionLocal() as db:
        assert award_xp(db, user_id, XpReward.LESSON_COMPLETE, uuid.uuid4())
        db.rollback()
    assert count_awards() == 0


def test_a_failure_after_the_award_leaves_no_partial_state(clean_db):
    """The award and a later change succeed or fail together.

    Stands in for a route: award XP, then a later statement in the same
    transaction fails. Nothing from the transaction may remain.
    """
    user_id = add_user()
    with SessionLocal() as db:
        award_xp(db, user_id, XpReward.LESSON_COMPLETE, uuid.uuid4())
        award_xp(db, user_id, XpReward.TEXT_ACTIVITY, uuid.uuid4())
        db.add(  # violates the positive-amount check: the commit must fail
            XpAward(
                user_id=user_id,
                source_type=XpSourceType.ACTIVITY,
                source_id=uuid.uuid4(),
                amount=-1,
            )
        )
        with pytest.raises(DBAPIError):
            db.commit()
        db.rollback()
    assert count_awards() == 0


def test_an_exception_in_the_route_after_the_award_discards_it(clean_db):
    user_id = add_user()

    def route():
        with SessionLocal() as db:
            try:
                award_xp(db, user_id, XpReward.LESSON_COMPLETE, uuid.uuid4())
                raise RuntimeError("something else in the route failed")
            except Exception:
                db.rollback()
                raise

    with pytest.raises(RuntimeError):
        route()
    assert count_awards() == 0


def test_a_duplicate_does_not_poison_the_transaction(clean_db):
    """ON CONFLICT DO NOTHING keeps the transaction usable after a repeat."""
    user_id, block_id = add_user(), uuid.uuid4()
    with SessionLocal() as db:
        assert award_xp(db, user_id, XpReward.TEXT_ACTIVITY, block_id) is not None
        assert award_xp(db, user_id, XpReward.TEXT_ACTIVITY, block_id) is None
        assert award_xp(db, user_id, XpReward.LESSON_COMPLETE, uuid.uuid4()) is not None
        db.commit()
    assert count_awards(user_id) == 2


def test_a_rolled_back_first_award_does_not_block_a_later_one(clean_db):
    user_id, source_id = add_user(), uuid.uuid4()
    with SessionLocal() as db:
        award_xp(db, user_id, XpReward.LESSON_COMPLETE, source_id)
        db.rollback()
    assert pay(user_id, XpReward.LESSON_COMPLETE, source_id) is not None
    assert count_awards(user_id) == 1


# --- the summary: totals and levels -----------------------------------------


def test_a_new_learner_starts_at_zero(clean_db):
    user_id = add_user()
    with SessionLocal() as db:
        summary = get_xp_summary(db, user_id, FIXED_NOW)

    assert summary.model_dump() == {
        "total_xp": 0,
        "level": 1,
        "level_start_xp": 0,
        "next_level_xp": 100,
        "xp_into_level": 0,
        "xp_to_next_level": 100,
        "daily_goal_xp": 50,
        "today_xp": 0,
        "goal_met": False,
        "streak_days": 0,
        "day_timezone": "Asia/Kolkata",
    }


def test_total_level_and_progress_come_from_the_ledger(clean_db):
    user_id = add_user()
    add_award_at(user_id, FIXED_NOW, amount=25, source_type=XpSourceType.LESSON)
    add_award_at(user_id, FIXED_NOW - timedelta(days=3), amount=10)
    add_award_at(user_id, FIXED_NOW - timedelta(days=9), amount=50, source_type=XpSourceType.ASSESSMENT)
    add_award_at(user_id, FIXED_NOW - timedelta(days=9), amount=5)
    add_award_at(user_id, FIXED_NOW - timedelta(days=20), amount=5)
    add_award_at(user_id, FIXED_NOW - timedelta(days=21), amount=10)
    add_award_at(user_id, FIXED_NOW - timedelta(days=22), amount=10)

    with SessionLocal() as db:
        summary = get_xp_summary(db, user_id, FIXED_NOW)

    assert summary.total_xp == 115
    assert summary.level == 2
    assert (summary.level_start_xp, summary.next_level_xp) == (100, 300)
    assert (summary.xp_into_level, summary.xp_to_next_level) == (15, 185)


@pytest.mark.parametrize(
    "total, level, into, to_next",
    [(99, 1, 99, 1), (100, 2, 0, 200), (299, 2, 199, 1), (300, 3, 0, 300)],
)
def test_level_changes_exactly_at_the_thresholds(clean_db, total, level, into, to_next):
    user_id = add_user()
    add_award_at(user_id, FIXED_NOW, amount=total)

    with SessionLocal() as db:
        summary = get_xp_summary(db, user_id, FIXED_NOW)

    assert (summary.level, summary.xp_into_level, summary.xp_to_next_level) == (
        level,
        into,
        to_next,
    )


def test_the_summary_matches_the_pure_rules(clean_db):
    user_id = add_user()
    add_award_at(user_id, FIXED_NOW, amount=325)
    with SessionLocal() as db:
        summary = get_xp_summary(db, user_id, FIXED_NOW)
    progress = xp.level_progress(summary.total_xp)
    assert summary.level == progress.level == 3
    assert summary.xp_to_next_level == progress.xp_to_next_level


def test_other_learners_awards_are_never_counted(clean_db):
    mine, theirs = add_user("me"), add_user("them")
    add_award_at(mine, FIXED_NOW, amount=10)
    add_award_at(theirs, FIXED_NOW, amount=500)
    add_award_at(theirs, FIXED_NOW - timedelta(days=1), amount=500)

    with SessionLocal() as db:
        summary = get_xp_summary(db, mine, FIXED_NOW)

    assert (summary.total_xp, summary.today_xp, summary.streak_days) == (10, 10, 1)


# --- the summary: today and the daily goal ----------------------------------


def test_today_is_the_asia_kolkata_calendar_day_with_exact_boundaries(clean_db):
    user_id = add_user()
    day_start = datetime(2026, 12, 12, 0, 0, 0, tzinfo=IST)
    add_award_at(user_id, day_start - timedelta(seconds=1), amount=1000)  # yesterday 23:59:59
    add_award_at(user_id, day_start, amount=7)  # today 00:00:00 (inclusive)
    add_award_at(user_id, day_start + timedelta(hours=23, minutes=59, seconds=59), amount=3)
    add_award_at(user_id, day_start + timedelta(days=1), amount=2000)  # tomorrow 00:00:00

    with SessionLocal() as db:
        summary = get_xp_summary(db, user_id, FIXED_NOW)

    assert summary.today_xp == 10


def test_the_day_boundary_is_ist_midnight_not_utc_midnight(clean_db):
    user_id = add_user()
    # 20:00 UTC on the 11th is 01:30 IST on the 12th: that is *today* in IST.
    add_award_at(user_id, datetime(2026, 12, 11, 20, 0, tzinfo=timezone.utc), amount=10)
    # 02:00 UTC on the 12th is 07:30 IST on the 12th: also today.
    add_award_at(user_id, datetime(2026, 12, 12, 2, 0, tzinfo=timezone.utc), amount=5)
    # 18:00 UTC on the 11th is 23:30 IST on the 11th: yesterday.
    add_award_at(user_id, datetime(2026, 12, 11, 18, 0, tzinfo=timezone.utc), amount=100)

    with SessionLocal() as db:
        summary = get_xp_summary(db, user_id, FIXED_NOW)

    assert summary.today_xp == 15


def test_the_summary_moves_to_the_next_day_at_ist_midnight(clean_db):
    user_id = add_user()
    add_award_at(user_id, datetime(2026, 12, 12, 23, 0, tzinfo=IST), amount=30)
    just_before = datetime(2026, 12, 12, 23, 59, 59, tzinfo=IST)
    just_after = datetime(2026, 12, 13, 0, 0, 0, tzinfo=IST)

    with SessionLocal() as db:
        assert get_xp_summary(db, user_id, just_before).today_xp == 30
        after = get_xp_summary(db, user_id, just_after)

    assert after.today_xp == 0
    assert after.streak_days == 1  # yesterday's XP still keeps the streak alive


@pytest.mark.parametrize("today_xp, met", [(49, False), (50, True), (51, True)])
def test_the_daily_goal_is_met_at_fifty(clean_db, today_xp, met):
    user_id = add_user()
    add_award_at(user_id, FIXED_NOW, amount=today_xp)
    with SessionLocal() as db:
        summary = get_xp_summary(db, user_id, FIXED_NOW)
    assert (summary.today_xp, summary.goal_met) == (today_xp, met)


def test_the_goal_adds_up_awards_from_different_sources(clean_db):
    user_id = add_user()
    add_award_at(user_id, FIXED_NOW, amount=5)
    add_award_at(user_id, FIXED_NOW, amount=10, source_type=XpSourceType.ACTIVITY)
    add_award_at(user_id, FIXED_NOW, amount=25, source_type=XpSourceType.LESSON)
    add_award_at(user_id, FIXED_NOW, amount=10)
    with SessionLocal() as db:
        summary = get_xp_summary(db, user_id, FIXED_NOW)
    assert summary.today_xp == 50 and summary.goal_met


# --- the summary: streaks ---------------------------------------------------


def ist_noon(days_ago: int) -> datetime:
    return datetime(2026, 12, 12, 12, 0, tzinfo=IST) - timedelta(days=days_ago)


def streak_for(offsets, now=FIXED_NOW) -> int:
    user_id = add_user()
    for days_ago in offsets:
        add_award_at(user_id, ist_noon(days_ago), amount=5)
    with SessionLocal() as db:
        return get_xp_summary(db, user_id, now).streak_days


def test_streak_counts_consecutive_days_ending_today(clean_db):
    assert streak_for([0, 1, 2, 3]) == 4


def test_any_xp_keeps_the_streak_even_below_the_daily_goal(clean_db):
    assert streak_for([0, 1]) == 2  # 5 XP a day, far below the 50 XP goal


def test_streak_is_still_alive_before_todays_first_award(clean_db):
    assert streak_for([1, 2, 3]) == 3


def test_a_missed_day_resets_the_streak(clean_db):
    assert streak_for([2, 3, 4]) == 0


def test_a_gap_stops_the_count(clean_db):
    assert streak_for([0, 1, 3, 4, 5]) == 2


def test_many_awards_on_one_day_count_as_one_day(clean_db):
    user_id = add_user()
    for minute in range(5):
        add_award_at(user_id, ist_noon(0) + timedelta(minutes=minute), amount=5)
    add_award_at(user_id, ist_noon(1), amount=5)
    with SessionLocal() as db:
        assert get_xp_summary(db, user_id, FIXED_NOW).streak_days == 2


def test_streak_days_are_ist_days_not_utc_days(clean_db):
    user_id = add_user()
    # 00:15 IST on the 12th is 18:45 UTC on the 11th. In UTC it would be the
    # same calendar day as the 23:30 IST award below; in IST it is the next day.
    add_award_at(user_id, datetime(2026, 12, 12, 0, 15, tzinfo=IST), amount=5)
    add_award_at(user_id, datetime(2026, 12, 11, 23, 30, tzinfo=IST), amount=5)
    with SessionLocal() as db:
        assert get_xp_summary(db, user_id, FIXED_NOW).streak_days == 2


def test_a_long_streak_is_counted_in_full(clean_db):
    assert streak_for(range(0, 60)) == 60


def test_the_sql_day_and_the_python_day_always_agree(clean_db):
    """The database groups awards by day; Python decides what today is."""
    user_id = add_user()
    moments = [
        datetime(2026, 12, 12, 18, 29, 59, tzinfo=timezone.utc),
        datetime(2026, 12, 12, 18, 30, 0, tzinfo=timezone.utc),
        datetime(2026, 12, 12, 0, 0, 0, tzinfo=IST),
        datetime(2026, 12, 12, 23, 59, 59, tzinfo=IST),
        datetime(2026, 12, 31, 18, 30, tzinfo=timezone.utc),
        datetime(2027, 2, 28, 18, 29, 59, tzinfo=timezone.utc),
    ]
    for moment in moments:
        add_award_at(user_id, moment, amount=5)

    with SessionLocal() as db:
        sql_days = set(
            db.scalars(
                select(func.date(func.timezone(xp.XP_TIMEZONE_NAME, XpAward.created_at)))
            )
        )
    assert sql_days == {xp.xp_day(moment) for moment in moments}


def test_summary_uses_the_current_time_by_default_and_rejects_naive_times(clean_db):
    user_id = add_user()
    with SessionLocal() as db:
        assert get_xp_summary(db, user_id).total_xp == 0
        with pytest.raises(ValueError):
            get_xp_summary(db, user_id, datetime(2026, 12, 12, 12, 0))


# --- award history ----------------------------------------------------------


@pytest.fixture
def seeded_content(clean_db):
    seed_all()
    with SessionLocal() as db:
        lesson = db.scalars(select(Lesson).order_by(Lesson.title)).first()
        assessment = db.scalars(select(Assessment).order_by(Assessment.title)).first()
        block = db.scalars(
            select(LessonContentBlock).where(LessonContentBlock.title.is_not(None))
        ).first()
        return {
            "lesson": (lesson.id, lesson.title),
            "assessment": (assessment.id, assessment.title),
            "block": (block.id, block.title),
        }


def test_history_lists_newest_first_with_readable_labels(seeded_content):
    user_id = add_user()
    lesson_id, lesson_title = seeded_content["lesson"]
    assessment_id, assessment_title = seeded_content["assessment"]
    block_id, block_title = seeded_content["block"]
    add_award_at(user_id, ist_noon(2), 5, XpSourceType.ACTIVITY, block_id)
    add_award_at(user_id, ist_noon(1), 25, XpSourceType.LESSON, lesson_id)
    add_award_at(user_id, ist_noon(0), 50, XpSourceType.ASSESSMENT, assessment_id)

    with SessionLocal() as db:
        history = get_recent_awards(db, user_id)

    assert [(h.source_type.value, h.amount) for h in history] == [
        ("assessment", 50),
        ("lesson", 25),
        ("activity", 5),
    ]
    assert [h.label for h in history] == [
        f"Assessment: {assessment_title}",
        f"Lesson: {lesson_title}",
        f"Activity: {block_title}",
    ]
    assert all(h.created_at.tzinfo is not None for h in history)


def test_history_says_so_when_the_content_has_been_removed(clean_db):
    user_id = add_user()
    add_award_at(user_id, ist_noon(0), 25, XpSourceType.LESSON)
    with SessionLocal() as db:
        (item,) = get_recent_awards(db, user_id)
    assert item.label == "Lesson: lesson (content removed)"
    assert item.amount == 25


def test_history_respects_the_limit_and_only_shows_own_awards(clean_db):
    mine, theirs = add_user("me"), add_user("them")
    for days_ago in range(5):
        add_award_at(mine, ist_noon(days_ago), 5)
    add_award_at(theirs, ist_noon(0), 5)

    with SessionLocal() as db:
        assert len(get_recent_awards(db, mine, limit=3)) == 3
        assert len(get_recent_awards(db, mine)) == 5
        assert get_recent_awards(db, add_user("nobody")) == []


@pytest.mark.parametrize("bad", [0, -1, 51, 1000])
def test_history_limit_must_be_between_one_and_fifty(clean_db, bad):
    with SessionLocal() as db:
        with pytest.raises(ValueError):
            get_recent_awards(db, add_user(), limit=bad)


@pytest.mark.parametrize("bad", [True, "5", 2.5, None])
def test_history_limit_must_be_an_integer(clean_db, bad):
    with SessionLocal() as db:
        with pytest.raises(TypeError):
            get_recent_awards(db, add_user(), limit=bad)
