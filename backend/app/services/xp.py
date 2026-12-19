"""XP rules for CyberRange.

This module is the single place that knows what XP is worth, how XP becomes a
level, and what counts as "today". It has two halves:

* the rules (amounts, levels, days, streaks, attempt eligibility) are pure:
  no database, no clock, no network, so a wrong rule cannot hide behind a
  query and each one is unit-tested on its own;
* the database half (``award_xp``, ``get_xp_summary`` and friends, at the
  bottom) is the only code that writes or reads the ``xp_awards`` table.

How an award stays safe. ``award_xp`` never commits: it runs inside the
caller's transaction, so the award and the progress change it belongs to are
saved together or not at all. It takes a row lock on the learner's ``users``
row, and inserts with ``ON CONFLICT DO NOTHING`` on the table's unique key
(user, source type, source id). The lock keeps one learner's XP writes in
order; the unique key is what guarantees a single award even if the lock were
missing, because the database itself decides which of two identical inserts
wins. Lock order across the code base is always lesson progress first, then
the user row; never the other way round.

Project-wide timezone: every "day" in Phase 2 (the daily goal and the streak)
is a calendar day in Asia/Kolkata (IST, UTC+05:30, no daylight saving). It is
one fixed zone for the whole project, not a per-user setting. A learner in
another zone sees their day roll over at 00:00 IST. Change ``XP_TIMEZONE_NAME``
to change it everywhere; nothing else in the code names a zone.

Note for Windows: the standard library looks the zone up in the operating
system's timezone data, which Windows does not ship. macOS and Linux (and the
Docker images used by this project) have it.
"""

import enum
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from math import isqrt
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import Date, cast, func, select, text
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.orm import Session

from app.models.assessment import Assessment, AssessmentAttempt
from app.models.learning import Lesson
from app.models.lesson_content import ContentBlockType, LessonContentBlock
from app.models.user import User
from app.models.xp import XpAward, XpSourceType
from app.schemas.xp import (
    XpAwardEntry,
    XpAwardInfo,
    XpHistoryItem,
    XpSummaryResponse,
)

# --- What XP is worth. The client never supplies these numbers. -------------

XP_TEXT_ACTIVITY = 5
XP_MULTIPLE_CHOICE_ACTIVITY = 10
XP_LESSON_COMPLETE = 25
XP_ASSESSMENT_FIRST_PASS = 50

# --- Daily goal, attempts, timezone ----------------------------------------

DAILY_GOAL_XP = 50

# Only the first three submissions of an assessment by one learner can earn XP.
# Later submissions are still allowed; they are unrewarded practice.
XP_ELIGIBLE_ATTEMPTS = 3

XP_TIMEZONE_NAME = "Asia/Kolkata"
XP_TIMEZONE = ZoneInfo(XP_TIMEZONE_NAME)


def _require_int(value: object, name: str, minimum: int) -> int:
    # bool is a subclass of int in Python, so True would otherwise pass as 1.
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
    if value < minimum:
        raise ValueError(f"{name} must be at least {minimum}, got {value}")
    return value


# --- Levels -----------------------------------------------------------------
#
# Total XP needed to reach level n is 50 * (n - 1) * n, so levels start at
# 0, 100, 300, 600, 1000 XP. This is the same formula the frontend has always
# used (frontend/src/lib/game.ts); the tests on both sides share one table.


def xp_to_reach(level: int) -> int:
    """Total XP at which ``level`` begins. Level 1 begins at 0."""
    _require_int(level, "level", 1)
    return 50 * (level - 1) * level


def level_for_xp(xp: int) -> int:
    """The level a learner with ``xp`` total XP is on.

    Solves 50 * (n - 1) * n <= xp for the largest n. With q = xp // 50 that
    is n * (n - 1) <= q, whose answer is (1 + isqrt(1 + 4q)) // 2. Integer
    square root means no loop and no rounding error, however large xp is.
    """
    _require_int(xp, "xp", 0)
    return (1 + isqrt(1 + 4 * (xp // 50))) // 2


@dataclass(frozen=True)
class LevelProgress:
    level: int
    level_start_xp: int
    next_level_xp: int
    xp_into_level: int
    xp_to_next_level: int


def level_progress(xp: int) -> LevelProgress:
    """Where ``xp`` sits inside its level, for the progress ring."""
    level = level_for_xp(xp)
    start = xp_to_reach(level)
    following = xp_to_reach(level + 1)
    return LevelProgress(
        level=level,
        level_start_xp=start,
        next_level_xp=following,
        xp_into_level=xp - start,
        xp_to_next_level=following - xp,
    )


# --- Daily goal -------------------------------------------------------------


def daily_goal_met(today_xp: int) -> bool:
    _require_int(today_xp, "today_xp", 0)
    return today_xp >= DAILY_GOAL_XP


# --- Days and streaks -------------------------------------------------------


def xp_day(moment: datetime) -> date:
    """The Asia/Kolkata calendar day that ``moment`` falls on.

    ``moment`` must carry a timezone. A naive datetime is refused because
    guessing its zone is how "today" ends up wrong by a few hours.
    """
    if moment.tzinfo is None or moment.tzinfo.utcoffset(moment) is None:
        raise ValueError("moment must be timezone-aware")
    return moment.astimezone(XP_TIMEZONE).date()


def day_bounds(day: date) -> tuple[datetime, datetime]:
    """Start (inclusive) and end (exclusive) of ``day`` in Asia/Kolkata.

    Both are timezone-aware, so they compare correctly with timestamptz
    columns: ``start <= created_at < end``.
    """
    if isinstance(day, datetime):
        raise TypeError("day must be a date, not a datetime")
    start = datetime(day.year, day.month, day.day, tzinfo=XP_TIMEZONE)
    following = day + timedelta(days=1)
    end = datetime(following.year, following.month, following.day, tzinfo=XP_TIMEZONE)
    return start, end


def streak_days(award_days: Iterable[date], today: date) -> int:
    """Length of the current streak, in days.

    A day counts when at least one XP award was made on it (the 50 XP daily
    goal is a separate target and does not decide the streak). The streak is
    the run of consecutive days that ends today, or ends yesterday when
    nothing has been earned yet today: the learner still has the rest of today
    to keep it going. Days after ``today`` never count, because the walk only
    goes backwards from today (or yesterday).
    """
    if isinstance(today, datetime):
        raise TypeError("today must be a date, not a datetime")

    days = set()
    for day in award_days:
        if isinstance(day, datetime):
            raise TypeError("award_days must contain dates, not datetimes")
        days.add(day)

    if today in days:
        cursor = today
    elif today - timedelta(days=1) in days:
        cursor = today - timedelta(days=1)
    else:
        return 0

    length = 0
    while cursor in days:
        length += 1
        cursor -= timedelta(days=1)
    return length


# --- Assessment attempts ----------------------------------------------------


def is_xp_eligible_attempt(attempt_number: int) -> bool:
    """True for attempts 1 to 3. ``attempt_number`` counts from 1."""
    _require_int(attempt_number, "attempt_number", 1)
    return attempt_number <= XP_ELIGIBLE_ATTEMPTS


# --- The rewards ------------------------------------------------------------


class XpReward(enum.Enum):
    """Every kind of award, with its source type and its fixed worth.

    Callers choose a reward from this list; they never pass an amount. That is
    how XP amounts stay a backend decision.
    """

    TEXT_ACTIVITY = (XpSourceType.ACTIVITY, XP_TEXT_ACTIVITY)
    MULTIPLE_CHOICE_ACTIVITY = (XpSourceType.ACTIVITY, XP_MULTIPLE_CHOICE_ACTIVITY)
    LESSON_COMPLETE = (XpSourceType.LESSON, XP_LESSON_COMPLETE)
    ASSESSMENT_FIRST_PASS = (XpSourceType.ASSESSMENT, XP_ASSESSMENT_FIRST_PASS)

    def __init__(self, source_type: XpSourceType, amount: int):
        self.source_type = source_type
        self.amount = amount


# --- Database half ----------------------------------------------------------

# How long a request waits for another of the same learner's requests to
# finish its XP write before giving up (PostgreSQL error 55P03). It only
# applies to the current transaction.
#
# Routes that pay XP must turn that error into a clean, retryable response.
# See "XP error handling" in app/api/routes/progress.py for the rule.
XP_LOCK_TIMEOUT = "10s"

HISTORY_MAX_LIMIT = 50


def reward_for_activity(block_type: ContentBlockType, interaction: str | None) -> XpReward:
    """The reward for completing one lesson activity, decided by the backend.

    The activity's stored type decides it; nothing the client sends can. A
    block type that cannot be completed yet has no reward.
    """
    if block_type == ContentBlockType.TEXT:
        return XpReward.TEXT_ACTIVITY
    if block_type == ContentBlockType.INTERACTIVE and interaction == "multiple_choice":
        return XpReward.MULTIPLE_CHOICE_ACTIVITY
    raise ValueError(f"No XP reward for a {block_type} activity ({interaction!r})")


def assessment_reward(attempt_number: int, passed: bool) -> XpReward | None:
    """The reward an assessment submission may earn, or None.

    Only a passing submission among the learner's first XP_ELIGIBLE_ATTEMPTS
    (3) submissions of that assessment can earn. Everything later is unrewarded
    practice. (The ledger separately guarantees the reward is paid at most once
    per learner and assessment.)
    """
    if not isinstance(passed, bool):
        raise TypeError(f"passed must be a bool, got {type(passed).__name__}")
    eligible = is_xp_eligible_attempt(attempt_number)  # also validates the number
    if passed and eligible:
        return XpReward.ASSESSMENT_FIRST_PASS
    return None


def next_attempt_number(db: Session, user_id: UUID, assessment_id: UUID) -> int:
    """The number (counting from 1) the learner's next submission will have.

    It is the count of their earlier attempts at this assessment, plus one.
    Call it ONLY after lock_user_for_xp() in the same transaction: the lock
    makes this learner's submissions take turns, and the count is read after
    the lock is held, so it sees every attempt that was committed before.
    Without the lock two parallel submissions could both read the same count.
    """
    earlier = db.scalar(
        select(func.count())
        .select_from(AssessmentAttempt)
        .where(
            AssessmentAttempt.user_id == user_id,
            AssessmentAttempt.assessment_id == assessment_id,
        )
    )
    return int(earlier) + 1


def lock_user_for_xp(db: Session, user_id: UUID) -> None:
    """Take the learner's row lock, held until the transaction ends.

    Everything that pays or counts XP for one learner takes this lock first,
    so two of their requests cannot interleave a "count, then insert". Calling
    it again inside the same transaction is harmless.
    """
    db.execute(
        text("SELECT set_config('lock_timeout', :timeout, true)"),
        {"timeout": XP_LOCK_TIMEOUT},
    )
    locked = db.scalar(select(User.id).where(User.id == user_id).with_for_update())
    if locked is None:
        raise LookupError(f"No user {user_id}")


def _insert_award(
    db: Session, user_id: UUID, reward: XpReward, source_id: UUID
) -> bool:
    """Insert one award unless the unique key already has it.

    ``ON CONFLICT DO NOTHING`` lets the database settle a race: of two
    identical inserts only one creates a row, and the other waits for it and
    then does nothing, without raising an error that would abort the whole
    transaction.
    """
    created = db.execute(
        postgres_insert(XpAward)
        .values(
            user_id=user_id,
            source_type=reward.source_type,
            source_id=source_id,
            amount=reward.amount,
            # The moment of this insert (still the database clock), not the
            # start of the transaction. Two awards paid in one request then
            # get different times, so "newest first" is a real order, not a
            # tie broken by a random id.
            created_at=func.clock_timestamp(),
        )
        .on_conflict_do_nothing(constraint="uq_xp_awards_user_source")
        .returning(XpAward.id)
    ).scalar_one_or_none()
    return created is not None


def award_xp(
    db: Session, user_id: UUID, reward: XpReward, source_id: UUID
) -> XpAwardEntry | None:
    """Pay ``reward`` to ``user_id`` for ``source_id``, at most once ever.

    Returns what was paid, or ``None`` if this learner was already paid for
    this source (a repeat, or a concurrent duplicate that lost the race).

    Does not commit. The caller commits, together with the progress change
    that earned the award; if anything fails, the caller's rollback removes
    the award with it.
    """
    if not isinstance(reward, XpReward):
        raise TypeError("reward must be an XpReward; amounts are not accepted")
    if not isinstance(source_id, UUID):
        raise TypeError("source_id must be a UUID")

    lock_user_for_xp(db, user_id)

    if not _insert_award(db, user_id, reward, source_id):
        return None
    return XpAwardEntry(source_type=reward.source_type, amount=reward.amount)


def get_total_xp(db: Session, user_id: UUID) -> int:
    """The learner's total XP: the sum of their awards."""
    return int(
        db.scalar(
            select(func.coalesce(func.sum(XpAward.amount), 0)).where(
                XpAward.user_id == user_id
            )
        )
    )


def award_info(total_before: int, paid: Iterable[XpAwardEntry]) -> XpAwardInfo:
    """Describe what one request earned, for the ``xp`` block of a response.

    ``total_before`` is the learner's total read *after* taking the user lock
    and *before* paying anything, so the level change reported is exact.
    """
    entries = list(paid)
    awarded = sum(entry.amount for entry in entries)
    total_after = total_before + awarded
    level_before = level_for_xp(total_before)
    level_after = level_for_xp(total_after)
    return XpAwardInfo(
        awarded=awarded,
        awards=entries,
        total_xp=total_after,
        level_before=level_before,
        level_after=level_after,
        leveled_up=level_after > level_before,
    )


def get_xp_summary(
    db: Session, user_id: UUID, now: datetime | None = None
) -> XpSummaryResponse:
    """The learner's progression, calculated from their awards.

    ``now`` exists so tests can fix the clock; real callers leave it out and
    get the current time. It must carry a timezone.
    """
    moment = now if now is not None else datetime.now(timezone.utc)
    today = xp_day(moment)
    day_start, day_end = day_bounds(today)

    total = get_total_xp(db, user_id)

    today_xp = int(
        db.scalar(
            select(func.coalesce(func.sum(XpAward.amount), 0)).where(
                XpAward.user_id == user_id,
                XpAward.created_at >= day_start,
                XpAward.created_at < day_end,
            )
        )
    )

    # Each award's Asia/Kolkata calendar day, worked out by the database.
    award_day = cast(func.timezone(XP_TIMEZONE_NAME, XpAward.created_at), Date)
    days = db.scalars(select(award_day).where(XpAward.user_id == user_id).distinct())

    progress = level_progress(total)
    return XpSummaryResponse(
        total_xp=total,
        level=progress.level,
        level_start_xp=progress.level_start_xp,
        next_level_xp=progress.next_level_xp,
        xp_into_level=progress.xp_into_level,
        xp_to_next_level=progress.xp_to_next_level,
        daily_goal_xp=DAILY_GOAL_XP,
        today_xp=today_xp,
        goal_met=daily_goal_met(today_xp),
        streak_days=streak_days(days, today),
        day_timezone=XP_TIMEZONE_NAME,
    )


def get_recent_awards(
    db: Session, user_id: UUID, limit: int = 20
) -> list[XpHistoryItem]:
    """The learner's newest awards with a readable label, newest first."""
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise TypeError("limit must be an integer")
    if not 1 <= limit <= HISTORY_MAX_LIMIT:
        raise ValueError(f"limit must be between 1 and {HISTORY_MAX_LIMIT}")

    awards = db.scalars(
        select(XpAward)
        .where(XpAward.user_id == user_id)
        .order_by(XpAward.created_at.desc(), XpAward.id.desc())
        .limit(limit)
    ).all()

    def titles(model, column, source_type: XpSourceType) -> dict[UUID, str | None]:
        ids = [a.source_id for a in awards if a.source_type == source_type]
        if not ids:
            return {}
        return dict(db.execute(select(model.id, column).where(model.id.in_(ids))).all())

    block_titles = titles(LessonContentBlock, LessonContentBlock.title, XpSourceType.ACTIVITY)
    lesson_titles = titles(Lesson, Lesson.title, XpSourceType.LESSON)
    assessment_titles = titles(Assessment, Assessment.title, XpSourceType.ASSESSMENT)

    def label(award: XpAward) -> str:
        # Content can be deleted after it paid out; the award still stands.
        if award.source_type == XpSourceType.ACTIVITY:
            known, title, noun, fallback = (
                award.source_id in block_titles,
                block_titles.get(award.source_id),
                "Activity",
                "lesson activity",
            )
        elif award.source_type == XpSourceType.LESSON:
            known, title, noun, fallback = (
                award.source_id in lesson_titles,
                lesson_titles.get(award.source_id),
                "Lesson",
                "lesson",
            )
        else:
            known, title, noun, fallback = (
                award.source_id in assessment_titles,
                assessment_titles.get(award.source_id),
                "Assessment",
                "assessment",
            )
        if not known:
            return f"{noun}: {fallback} (content removed)"
        return f"{noun}: {title or fallback}"

    return [
        XpHistoryItem(
            source_type=award.source_type,
            amount=award.amount,
            label=label(award),
            created_at=award.created_at,
        )
        for award in awards
    ]
