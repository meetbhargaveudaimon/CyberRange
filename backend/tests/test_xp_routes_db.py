"""GET /progress/xp and GET /progress/xp/history, through the real API.

Needs a migrated *_test database (marker ``db``); the guarded ``clean_db``
fixture empties it before and after each test. Nothing here deletes rows.

Users are inserted directly and given a real signed token, so what is tested
is the route, the dependency chain (token -> user -> role) and the database,
not the registration flow (covered in test_api_db.py).

The day and streak arithmetic is tested in test_xp_db.py. Here the clock is
frozen only so the exact response body can be asserted without depending on
what time the suite happens to run.
"""

import json
import logging
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.api.routes import progress
from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models.learning import Lesson
from app.models.progress import LessonProgress
from app.models.user import User, UserRole
from app.models.xp import XpAward, XpSourceType
from app.schemas.xp import XpHistoryItem, XpSummaryResponse
from app.services import xp
from app.services.seed_all import seed_all
from app.services.xp import XpReward, award_xp, lock_user_for_xp

pytestmark = pytest.mark.db

IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime(2026, 12, 13, 10, 0, tzinfo=IST)  # Sunday 10:00 IST

SUMMARY_URL = "/api/v1/progress/xp"
HISTORY_URL = "/api/v1/progress/xp/history"


# --- helpers ----------------------------------------------------------------


@pytest.fixture
def client(clean_db):
    return TestClient(app)


@pytest.fixture
def frozen_clock(monkeypatch):
    """Make the summary route use NOW instead of the real time."""
    real = progress.get_xp_summary
    monkeypatch.setattr(
        progress, "get_xp_summary", lambda db, user_id: real(db, user_id, now=NOW)
    )


def make_user(
    role: UserRole = UserRole.LEARNER, is_active: bool = True
) -> tuple[uuid.UUID, dict[str, str]]:
    """Insert a user and return (id, Authorization headers for a real token)."""
    with SessionLocal() as db:
        user = User(
            email=f"{role.value}-{uuid.uuid4().hex[:8]}@example.com",
            full_name="Route Test User",
            password_hash="not-a-real-hash",
            role=role,
            is_active=is_active,
        )
        db.add(user)
        db.commit()
        user_id = user.id
    return user_id, {"Authorization": f"Bearer {create_access_token(str(user_id))}"}


def add_award(
    user_id: uuid.UUID,
    created_at: datetime,
    amount: int = 10,
    source_type: XpSourceType = XpSourceType.ACTIVITY,
    source_id: uuid.UUID | None = None,
) -> uuid.UUID:
    source_id = source_id or uuid.uuid4()
    with SessionLocal() as db:
        db.add(
            XpAward(
                user_id=user_id,
                source_type=source_type,
                source_id=source_id,
                amount=amount,
                created_at=created_at,
            )
        )
        db.commit()
    return source_id


def ledger_snapshot() -> list[tuple]:
    """Every column of every award, in a fixed order."""
    with SessionLocal() as db:
        rows = db.execute(
            select(
                XpAward.id,
                XpAward.user_id,
                XpAward.source_type,
                XpAward.source_id,
                XpAward.amount,
                XpAward.created_at,
            ).order_by(XpAward.id)
        ).all()
    return [tuple(row) for row in rows]


def count_rows(model) -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(model))


# --- authentication ---------------------------------------------------------


@pytest.mark.parametrize("url", [SUMMARY_URL, HISTORY_URL])
def test_both_routes_require_authentication(client, url):
    response = client.get(url)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("url", [SUMMARY_URL, HISTORY_URL])
@pytest.mark.parametrize(
    "authorization",
    ["Bearer not-a-real-token", "Bearer ", "Basic abc", "garbage"],
)
def test_a_bad_token_is_rejected(client, url, authorization):
    response = client.get(url, headers={"Authorization": authorization})

    assert response.status_code == 401


@pytest.mark.parametrize("url", [SUMMARY_URL, HISTORY_URL])
def test_a_token_for_a_user_that_no_longer_exists_is_rejected(client, url):
    ghost = {"Authorization": f"Bearer {create_access_token(str(uuid.uuid4()))}"}

    assert client.get(url, headers=ghost).status_code == 401


@pytest.mark.parametrize("url", [SUMMARY_URL, HISTORY_URL])
@pytest.mark.parametrize("role", [UserRole.INSTRUCTOR, UserRole.ADMIN])
def test_only_learners_have_xp(client, url, role):
    """Same rule as the other /progress routes: they are learner-only."""
    _, headers = make_user(role=role)

    assert client.get(url, headers=headers).status_code == 403


@pytest.mark.parametrize("url", [SUMMARY_URL, HISTORY_URL])
def test_an_inactive_learner_is_refused(client, url):
    _, headers = make_user(is_active=False)

    assert client.get(url, headers=headers).status_code == 403


# --- GET /progress/xp -------------------------------------------------------


def test_a_new_learner_has_a_zeroed_summary(client, frozen_clock):
    _, headers = make_user()

    response = client.get(SUMMARY_URL, headers=headers)

    assert response.status_code == 200
    assert response.json() == {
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


def test_the_summary_is_calculated_from_the_ledger(client, frozen_clock):
    user_id, headers = make_user()
    add_award(user_id, NOW - timedelta(hours=1), 10)  # today, 09:00
    add_award(user_id, NOW - timedelta(hours=2), 25, XpSourceType.LESSON)  # today
    add_award(user_id, NOW - timedelta(days=1), 5)  # yesterday

    response = client.get(SUMMARY_URL, headers=headers)

    assert response.status_code == 200
    assert response.json() == {
        "total_xp": 40,
        "level": 1,
        "level_start_xp": 0,
        "next_level_xp": 100,
        "xp_into_level": 40,
        "xp_to_next_level": 60,
        "daily_goal_xp": 50,
        "today_xp": 35,
        "goal_met": False,
        "streak_days": 2,
        "day_timezone": "Asia/Kolkata",
    }


def test_the_summary_follows_the_approved_schema(client, frozen_clock):
    user_id, headers = make_user()
    add_award(user_id, NOW - timedelta(hours=1), 50, XpSourceType.ASSESSMENT)

    body = client.get(SUMMARY_URL, headers=headers).json()

    assert set(body) == set(XpSummaryResponse.model_fields)
    assert XpSummaryResponse(**body).goal_met is True
    # Presentation is the frontend's job; the server never sends rank names.
    assert "rank" not in json.dumps(body).lower()


def test_the_summary_uses_the_real_clock_when_not_frozen(client):
    user_id, headers = make_user()
    add_award(user_id, datetime.now(timezone.utc), 10)

    body = client.get(SUMMARY_URL, headers=headers).json()

    # Not asserting today_xp: a request just after IST midnight would see 0.
    assert body["total_xp"] == 10
    assert body["day_timezone"] == "Asia/Kolkata"


def test_the_summary_ignores_any_user_named_in_the_request(client, frozen_clock):
    mine, my_headers = make_user()
    theirs, _ = make_user()
    add_award(mine, NOW - timedelta(hours=1), 10)
    add_award(theirs, NOW - timedelta(hours=1), 500, XpSourceType.ASSESSMENT)

    for extra in (
        f"?user_id={theirs}",
        f"?userId={theirs}",
        f"?id={theirs}",
        f"?user={theirs}",
    ):
        response = client.get(SUMMARY_URL + extra, headers=my_headers)
        assert response.status_code == 200
        assert response.json()["total_xp"] == 10, extra

    response = client.get(
        SUMMARY_URL, headers={**my_headers, "X-User-Id": str(theirs)}
    )
    assert response.json()["total_xp"] == 10


def test_each_learner_sees_only_their_own_summary(client, frozen_clock):
    first, first_headers = make_user()
    second, second_headers = make_user()
    add_award(first, NOW - timedelta(hours=1), 10)
    add_award(second, NOW - timedelta(hours=1), 50, XpSourceType.ASSESSMENT)
    add_award(second, NOW - timedelta(days=1), 25, XpSourceType.LESSON)

    a = client.get(SUMMARY_URL, headers=first_headers).json()
    b = client.get(SUMMARY_URL, headers=second_headers).json()

    assert (a["total_xp"], a["streak_days"], a["goal_met"]) == (10, 1, False)
    assert (b["total_xp"], b["streak_days"], b["goal_met"]) == (75, 2, True)


# --- GET /progress/xp/history -----------------------------------------------


def test_history_is_empty_for_a_new_learner(client):
    _, headers = make_user()

    response = client.get(HISTORY_URL, headers=headers)

    assert response.status_code == 200
    assert response.json() == {"awards": []}


def test_history_lists_awards_newest_first_with_the_approved_fields(client):
    user_id, headers = make_user()
    old = add_award(user_id, NOW - timedelta(days=2), 5)
    newest = add_award(user_id, NOW - timedelta(minutes=5), 50, XpSourceType.ASSESSMENT)
    middle = add_award(user_id, NOW - timedelta(days=1), 25, XpSourceType.LESSON)

    response = client.get(HISTORY_URL, headers=headers)

    assert response.status_code == 200
    awards = response.json()["awards"]
    assert [(a["source_type"], a["amount"]) for a in awards] == [
        ("assessment", 50),
        ("lesson", 25),
        ("activity", 5),
    ]
    for award in awards:
        assert set(award) == set(XpHistoryItem.model_fields)
        XpHistoryItem(**award)  # parses against the approved schema
    # Ids of the content are not exposed, only a readable label.
    assert str(old) not in response.text
    assert str(newest) not in response.text
    assert str(middle) not in response.text


def test_history_labels_use_the_real_content_titles(client):
    seed_all()
    user_id, headers = make_user()
    with SessionLocal() as db:
        lesson = db.scalars(select(Lesson).order_by(Lesson.title)).first()
        title, lesson_id = lesson.title, lesson.id
    add_award(user_id, NOW, 25, XpSourceType.LESSON, lesson_id)

    awards = client.get(HISTORY_URL, headers=headers).json()["awards"]

    assert awards[0]["label"] == f"Lesson: {title}"


def test_history_times_are_timezone_aware(client):
    user_id, headers = make_user()
    add_award(user_id, NOW, 10)

    stamp = client.get(HISTORY_URL, headers=headers).json()["awards"][0]["created_at"]

    assert datetime.fromisoformat(stamp) == NOW
    assert datetime.fromisoformat(stamp).utcoffset() is not None


def test_awards_paid_in_one_request_are_listed_in_the_order_they_were_paid(client):
    """Two awards in a single transaction used to share a timestamp, which
    left their order to a random id. Each now gets its own insert-time stamp."""
    user_id, headers = make_user()
    paid_in_order = [
        XpReward.TEXT_ACTIVITY,  # 5
        XpReward.MULTIPLE_CHOICE_ACTIVITY,  # 10
        XpReward.LESSON_COMPLETE,  # 25
        XpReward.ASSESSMENT_FIRST_PASS,  # 50
    ] * 3  # twelve awards, one transaction; amounts repeat, sources do not
    with SessionLocal() as db:
        for reward in paid_in_order:
            award_xp(db, user_id, reward, uuid.uuid4())
        db.commit()

    # The timestamps themselves strictly increase in the order of payment...
    with SessionLocal() as db:
        stamps = db.scalars(
            select(XpAward.created_at).where(XpAward.user_id == user_id).order_by(XpAward.created_at)
        ).all()
    assert len(set(stamps)) == len(paid_in_order)

    # ...so history is exactly the payment order, reversed, every time.
    expected = [reward.amount for reward in reversed(paid_in_order)]
    for _ in range(3):
        awards = client.get(HISTORY_URL + "?limit=50", headers=headers).json()["awards"]
        assert [a["amount"] for a in awards] == expected


def test_rows_with_identical_timestamps_are_ordered_by_id_descending(client):
    """If two rows do share a timestamp (for example rows imported together),
    the id decides: a fixed rule, not whatever order the database returns."""
    user_id, headers = make_user()
    for amount in range(1, 9):  # distinct amounts identify the rows
        add_award(user_id, NOW, amount)
    with SessionLocal() as db:
        by_id_desc = db.execute(
            select(XpAward.amount).where(XpAward.user_id == user_id).order_by(XpAward.id.desc())
        ).scalars().all()
    assert by_id_desc != sorted(by_id_desc), "ids happened to match insertion order; rerun"

    for _ in range(3):
        awards = client.get(HISTORY_URL, headers=headers).json()["awards"]
        assert [a["amount"] for a in awards] == by_id_desc


def test_history_only_shows_the_callers_own_awards(client):
    # Created in this order on purpose: the caller is NOT the oldest user, so
    # a route that wrongly picked "the first user" would be caught.
    theirs, their_headers = make_user()
    mine, my_headers = make_user()
    add_award(mine, NOW, 10)
    add_award(theirs, NOW, 50, XpSourceType.ASSESSMENT)
    add_award(theirs, NOW - timedelta(minutes=1), 25, XpSourceType.LESSON)

    for extra in ("", f"?user_id={theirs}", f"?userId={theirs}"):
        response = client.get(HISTORY_URL + extra, headers=my_headers)
        assert response.status_code == 200
        assert [a["amount"] for a in response.json()["awards"]] == [10], extra

    # And the other way round: each learner gets exactly their own list.
    theirs_body = client.get(HISTORY_URL + f"?user_id={mine}", headers=their_headers)
    assert [a["amount"] for a in theirs_body.json()["awards"]] == [50, 25]


# --- history limit ----------------------------------------------------------


def seed_many(user_id: uuid.UUID, count: int) -> None:
    for i in range(count):
        add_award(user_id, NOW - timedelta(minutes=i), 5)


def test_history_returns_twenty_by_default(client):
    user_id, headers = make_user()
    seed_many(user_id, 25)

    assert len(client.get(HISTORY_URL, headers=headers).json()["awards"]) == 20


@pytest.mark.parametrize("limit, expected", [(1, 1), (3, 3), (50, 50)])
def test_history_honours_a_valid_limit(client, limit, expected):
    user_id, headers = make_user()
    seed_many(user_id, 55)

    response = client.get(HISTORY_URL, params={"limit": limit}, headers=headers)

    assert response.status_code == 200
    assert len(response.json()["awards"]) == expected


def test_a_limit_larger_than_the_history_just_returns_everything(client):
    user_id, headers = make_user()
    seed_many(user_id, 4)

    awards = client.get(HISTORY_URL, params={"limit": 50}, headers=headers).json()

    assert len(awards["awards"]) == 4


def test_the_limit_keeps_the_newest_awards(client):
    user_id, headers = make_user()
    for i in range(10):
        add_award(user_id, NOW - timedelta(hours=i), i + 1)  # amount 1 is newest

    awards = client.get(HISTORY_URL, params={"limit": 3}, headers=headers).json()

    assert [a["amount"] for a in awards["awards"]] == [1, 2, 3]


@pytest.mark.parametrize("bad", ["0", "-1", "51", "100", "1000000", "abc", "2.5", "", "1e1", "%20"])
def test_an_invalid_limit_is_rejected_before_any_query(client, bad):
    _, headers = make_user()

    response = client.get(HISTORY_URL + f"?limit={bad}", headers=headers)

    assert response.status_code == 422
    assert "limit" in json.dumps(response.json()["detail"])


def test_invalid_limits_are_rejected_even_when_there_is_nothing_to_return(client):
    _, headers = make_user()  # no awards: only validation can say 422

    assert client.get(HISTORY_URL + "?limit=51", headers=headers).status_code == 422
    assert client.get(HISTORY_URL + "?limit=50", headers=headers).status_code == 200


# --- read-only behaviour ----------------------------------------------------


def test_reading_never_changes_the_ledger_or_progress(client, frozen_clock):
    user_id, headers = make_user()
    other, _ = make_user()
    add_award(user_id, NOW - timedelta(hours=1), 10)
    add_award(other, NOW - timedelta(hours=1), 25, XpSourceType.LESSON)
    before = ledger_snapshot()
    tables = (count_rows(XpAward), count_rows(User), count_rows(LessonProgress))

    for _ in range(3):
        assert client.get(SUMMARY_URL, headers=headers).status_code == 200
        assert client.get(HISTORY_URL, headers=headers).status_code == 200
        assert client.get(HISTORY_URL + "?limit=1", headers=headers).status_code == 200
        assert client.get(HISTORY_URL + "?limit=0", headers=headers).status_code == 422
        assert client.get(SUMMARY_URL).status_code == 401

    assert ledger_snapshot() == before
    assert (count_rows(XpAward), count_rows(User), count_rows(LessonProgress)) == tables


def test_a_new_learner_is_not_given_any_award_by_looking(client, frozen_clock):
    _, headers = make_user()

    client.get(SUMMARY_URL, headers=headers)
    client.get(HISTORY_URL, headers=headers)

    assert count_rows(XpAward) == 0


@pytest.mark.parametrize("url", [SUMMARY_URL, HISTORY_URL])
@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_the_routes_accept_no_writing_methods(client, url, method):
    user_id, headers = make_user()
    add_award(user_id, NOW, 10)
    before = ledger_snapshot()

    response = getattr(client, method)(url, headers=headers)

    assert response.status_code == 405
    assert ledger_snapshot() == before


@pytest.mark.parametrize(
    "url, target",
    [(SUMMARY_URL, "get_xp_summary"), (HISTORY_URL, "get_recent_awards")],
)
def test_the_database_itself_refuses_a_write_from_a_read_route(
    client, monkeypatch, caplog, url, target
):
    """Even if a bug tried to pay or delete XP inside a read route, PostgreSQL
    would refuse: the route's transaction is READ ONLY."""
    user_id, headers = make_user()
    add_award(user_id, NOW, 10)
    before = ledger_snapshot()

    def sneaky_write(db, user, *args, **kwargs):
        db.add(
            XpAward(
                user_id=user,
                source_type=XpSourceType.LESSON,
                source_id=uuid.uuid4(),
                amount=9999,
            )
        )
        db.flush()

    monkeypatch.setattr(progress, target, sneaky_write)
    with caplog.at_level(logging.ERROR):
        response = client.get(url, headers=headers)

    assert response.status_code == 503
    assert "read-only" in caplog.text.lower()  # the server log says why
    assert ledger_snapshot() == before

    def sneaky_delete(db, user, *args, **kwargs):
        db.execute(XpAward.__table__.delete())

    monkeypatch.setattr(progress, target, sneaky_delete)
    assert client.get(url, headers=headers).status_code == 503
    assert ledger_snapshot() == before


def test_a_read_does_not_leave_its_connection_read_only(client, frozen_clock):
    """READ ONLY ends with the transaction. If it leaked into the connection
    pool, the next request to reuse that connection could never write."""
    user_id, headers = make_user()

    for _ in range(12):  # more reads than the pool has connections
        assert client.get(SUMMARY_URL, headers=headers).status_code == 200
        assert client.get(HISTORY_URL, headers=headers).status_code == 200

    for _ in range(12):
        with SessionLocal() as db:
            award_xp(db, user_id, XpReward.TEXT_ACTIVITY, uuid.uuid4())
            db.commit()
    assert count_rows(XpAward) == 12


def test_reads_do_not_wait_for_a_learner_who_is_being_paid(client, frozen_clock):
    """A read takes no row locks, so a learner polling their XP is never held
    up by (and never holds up) a request that is paying them."""
    user_id, headers = make_user()
    holding, release = threading.Event(), threading.Event()

    def hold_the_lock():
        with SessionLocal() as db:
            lock_user_for_xp(db, user_id)
            holding.set()
            release.wait(20)
            db.commit()

    holder = threading.Thread(target=hold_the_lock)
    holder.start()
    assert holding.wait(15)
    try:
        started = time.monotonic()
        assert client.get(SUMMARY_URL, headers=headers).status_code == 200
        assert client.get(HISTORY_URL, headers=headers).status_code == 200
        elapsed = time.monotonic() - started
    finally:
        release.set()
        holder.join(20)

    assert elapsed < 5, f"reads waited {elapsed:.1f}s for a lock"


# --- database errors do not leak --------------------------------------------

SECRETS = (
    "hunter2",
    "127.0.0.1",
    "secret_table",
    "SELECT",
    "password",
    "psycopg",
    "Traceback",
    "OperationalError",
)


def failing_database(*_args, **_kwargs):
    raise OperationalError(
        "SELECT secret_table.hunter2 FROM secret_table WHERE password = 'hunter2'",
        {"password": "hunter2"},
        Exception("connection to server at 127.0.0.1 port 5432 failed: psycopg"),
    )


@pytest.mark.parametrize(
    "url, target",
    [(SUMMARY_URL, "get_xp_summary"), (HISTORY_URL, "get_recent_awards")],
)
def test_a_database_error_becomes_a_clean_retryable_503(
    client, monkeypatch, caplog, url, target
):
    _, headers = make_user()
    monkeypatch.setattr(progress, target, failing_database)

    with caplog.at_level(logging.ERROR):
        response = client.get(url, headers=headers)

    assert response.status_code == 503
    assert response.json() == {"detail": progress.XP_UNAVAILABLE_DETAIL}
    assert response.headers["retry-after"] == progress.XP_RETRY_AFTER_SECONDS
    for secret in SECRETS:
        assert secret not in response.text
        assert secret not in json.dumps(dict(response.headers))
    # The operator, not the client, gets the detail.
    assert "Could not read the XP" in caplog.text
    assert "hunter2" in caplog.text or "secret_table" in caplog.text


def test_a_programming_error_is_not_mistaken_for_an_outage(client, monkeypatch):
    """Only database errors become 503. A bug in the service is a normal 500
    (FastAPI's generic response), not a misleading 'try again'."""
    _, headers = make_user()

    def bug(*_args, **_kwargs):
        raise RuntimeError("boom with internal detail")

    monkeypatch.setattr(progress, "get_xp_summary", bug)
    failing = TestClient(app, raise_server_exceptions=False)

    response = failing.get(SUMMARY_URL, headers=headers)

    assert response.status_code == 500
    assert "internal detail" not in response.text


def test_the_documented_lock_timeout_error_is_what_award_xp_really_raises(
    clean_db, monkeypatch
):
    """The error handling note in progress.py says a 10 s lock timeout surfaces
    as OperationalError with sqlstate 55P03. Prove that note is true, so the
    later award-writing routes can rely on it. (The route-level translation
    itself is implemented in a later step and is not tested here.)"""
    monkeypatch.setattr(xp, "XP_LOCK_TIMEOUT", "300ms")
    user_id, _ = make_user()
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

    assert count_rows(XpAward) == 0
    # ... and the response a route would send is the same clean 503.
    error = progress.xp_unavailable()
    assert (error.status_code, error.detail) == (503, progress.XP_UNAVAILABLE_DETAIL)
    assert error.headers == {"Retry-After": progress.XP_RETRY_AFTER_SECONDS}
