import logging
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_roles
from app.models.learning import Course, LearningPath, Lesson, Module
from app.models.lesson_content import (
    ContentBlockType,
    LessonContentBlock,
    LessonVariant,
)
from app.models.progress import (
    LessonActivityProgress,
    LessonProgress,
    LessonProgressStatus,
)
from app.models.user import User, UserRole
from app.schemas.progress import (
    ActivityCompletionResponse,
    CompleteActivityRequest,
    LessonProgressResponse,
    LessonProgressSummaryResponse,
    StartLessonRequest,
)
from app.schemas.xp import XpAwardEntry, XpHistoryResponse, XpSummaryResponse
from app.services.xp import (
    HISTORY_MAX_LIMIT,
    XpReward,
    award_info,
    award_xp,
    get_recent_awards,
    get_total_xp,
    get_xp_summary,
    lock_user_for_xp,
    reward_for_activity,
)

logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/progress",
    tags=["Progress"],
)


def update_lesson_completion(
    db: Session,
    progress: LessonProgress,
    current_time: datetime,
) -> None:
    if progress.selected_variant_id is None:
        raise ValueError("Lesson progress has no selected variant.")

    total_activities = (
        db.scalar(
            select(func.count(LessonContentBlock.id)).where(
                LessonContentBlock.variant_id == progress.selected_variant_id,
                LessonContentBlock.block_type.in_(
                    [
                        ContentBlockType.TEXT,
                        ContentBlockType.INTERACTIVE,
                    ]
                ),
            )
        )
        or 0
    )

    completed_activities = (
        db.scalar(
            select(func.count(LessonActivityProgress.id))
            .join(
                LessonContentBlock,
                LessonActivityProgress.content_block_id == LessonContentBlock.id,
            )
            .where(
                LessonActivityProgress.lesson_progress_id == progress.id,
                LessonActivityProgress.is_completed.is_(True),
                LessonContentBlock.variant_id == progress.selected_variant_id,
                LessonContentBlock.block_type.in_(
                    [
                        ContentBlockType.TEXT,
                        ContentBlockType.INTERACTIVE,
                    ]
                ),
            )
        )
        or 0
    )

    if total_activities == 0:
        percentage = 0
    else:
        percentage = round((completed_activities / total_activities) * 100)

    progress.completion_percentage = percentage
    progress.last_activity_at = current_time

    if total_activities > 0 and completed_activities == total_activities:
        progress.status = LessonProgressStatus.COMPLETED

        if progress.completed_at is None:
            progress.completed_at = current_time
    else:
        progress.status = LessonProgressStatus.IN_PROGRESS
        progress.completed_at = None


@router.get(
    "/summary",
    response_model=LessonProgressSummaryResponse,
)
def get_lesson_progress_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.LEARNER)),
):
    total_lessons = (
        db.scalar(
            select(func.count(Lesson.id))
            .join(Module, Lesson.module_id == Module.id)
            .join(Course, Module.course_id == Course.id)
            .join(LearningPath, Course.learning_path_id == LearningPath.id)
            .where(
                Lesson.is_published.is_(True),
                Module.is_published.is_(True),
                Course.is_published.is_(True),
                LearningPath.is_published.is_(True),
            )
        )
        or 0
    )

    progress_records = db.scalars(
        select(LessonProgress)
        .join(Lesson, LessonProgress.lesson_id == Lesson.id)
        .join(Module, Lesson.module_id == Module.id)
        .join(Course, Module.course_id == Course.id)
        .join(LearningPath, Course.learning_path_id == LearningPath.id)
        .where(
            LessonProgress.user_id == current_user.id,
            Lesson.is_published.is_(True),
            Module.is_published.is_(True),
            Course.is_published.is_(True),
            LearningPath.is_published.is_(True),
        )
    ).all()

    completed = sum(
        progress.status == LessonProgressStatus.COMPLETED
        for progress in progress_records
    )

    in_progress = sum(
        progress.status == LessonProgressStatus.IN_PROGRESS
        for progress in progress_records
    )

    not_started = total_lessons - completed - in_progress

    total_completion = sum(
        progress.completion_percentage for progress in progress_records
    )

    average_completion = total_completion / total_lessons if total_lessons > 0 else 0.0

    return LessonProgressSummaryResponse(
        total_lessons=total_lessons,
        not_started=not_started,
        in_progress=in_progress,
        completed=completed,
        average_completion_percentage=round(average_completion, 2),
    )


# --- XP error handling --------------------------------------------------------
#
# A database error must never reach the client: its text can contain SQL, table
# and column names, parameters and connection details. XP routes therefore catch
# SQLAlchemyError, log it on the server and answer with xp_unavailable().
#
# Read routes (GET /progress/xp and /progress/xp/history): any SQLAlchemyError
# becomes 503 with a fixed message and a Retry-After header. Reads take no row
# locks, so they cannot hit the lock timeout.
#
# Award-writing routes (POST .../activities/{block_id}/complete; assessment
# submission follows in a later step): the same rule, applied by
# translate_write_error() below. award_xp() takes the learner's user-row lock
# with a transaction-local lock_timeout of XP_LOCK_TIMEOUT (10 s). If another
# request of the same learner holds that lock for longer, PostgreSQL raises
# SQLSTATE 55P03 (lock_not_available), which SQLAlchemy surfaces as
# OperationalError whose ``orig.sqlstate`` is "55P03". The route then:
#   1. rolls the whole transaction back, so neither the award nor the progress
#      change is kept,
#   2. answers xp_unavailable(): 503 with a fixed message and Retry-After,
#      never including str(error).
# Retrying is safe: progress changes are idempotent by state and awards are
# idempotent by the unique (user, source type, source id) key, so a retry after
# a timeout can pay at most once.
#
# Before and after the commit. A writing route does all of its database work
# BEFORE the commit, builds the answer it will send from values it already
# holds, and then commits. Once commit() has returned, the progress and XP are
# permanent, so nothing after that line touches the database, rolls back or
# can produce an error response: it only returns the prepared answer. (A
# refresh or reload after the commit could fail and wrongly tell the learner
# that nothing was saved.) An error raised BY commit() leaves the outcome
# uncertain if the connection failed at that moment: the transaction normally
# did not commit, but the client cannot be told so. The 503 therefore says only
# that the request could not be completed or confirmed. Retrying is designed to
# be safe: progress changes are idempotent by state and awards by their unique
# key, so a retry cannot pay twice. (An assessment submission is the one write
# that is not idempotent: if the first try did commit, the retry is recorded as
# one more attempt, which counts toward the three XP-eligible attempts.)
#
# Every other database error in a writing route also rolls back and never
# reaches the client, but its status depends on whether a retry could help:
#   - OperationalError (a lost connection, a detected deadlock, a serialisation
#     failure, the lock timeout): transient, so the same retryable 503;
#   - anything else (a constraint violation, a bad statement): retrying would
#     fail the same way, so a fixed 500 "Unable to ..." message.

XP_UNAVAILABLE_DETAIL = "The service is temporarily unavailable. Please try again shortly."
XP_RETRY_AFTER_SECONDS = "5"


def xp_unavailable() -> HTTPException:
    """The one clean, retryable answer for a database failure.

    The wording is neutral on purpose: it says nothing about XP, and nothing
    about whether anything was saved. It is only ever sent when the commit did
    not succeed (see "Before and after the commit" above).
    """
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=XP_UNAVAILABLE_DETAIL,
        headers={"Retry-After": XP_RETRY_AFTER_SECONDS},
    )


LOCK_NOT_AVAILABLE = "55P03"  # PostgreSQL: lock_not_available (lock_timeout hit)


def is_lock_timeout(error: BaseException) -> bool:
    """True if ``error`` is PostgreSQL giving up on a lock after lock_timeout."""
    return getattr(getattr(error, "orig", None), "sqlstate", None) == LOCK_NOT_AVAILABLE


def translate_write_error(
    db: Session, error: SQLAlchemyError, action: str, detail: str | None = None
) -> HTTPException:
    """Roll back and turn a database error into a clean HTTP error.

    Used by routes that write. The caller raises the result. Nothing from
    ``error`` (SQL, parameters, table names, host) is put in the response; the
    details go to the server log only. ``detail`` lets a route keep the exact
    500 message it already had; the default is "Unable to <action>.".
    """
    try:
        db.rollback()
    except SQLAlchemyError:
        logger.exception("Rollback failed while trying to %s", action)

    if is_lock_timeout(error):
        logger.warning("Gave up waiting for the learner's XP lock while trying to %s", action)
        return xp_unavailable()

    if isinstance(error, OperationalError):
        logger.exception("Transient database error while trying to %s", action)
        return xp_unavailable()

    logger.exception("Database error while trying to %s", action)
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=detail or f"Unable to {action}.",
    )


XP_WRITE_RESPONSES = {
    503: {
        "description": (
            "The request could not be completed or confirmed (for example the "
            "learner's XP lock was busy, or the connection failed while saving). "
            "Retry after the Retry-After delay. XP awards are idempotent, so a "
            "retry cannot pay the same award twice; a retried assessment "
            "submission may be recorded as a further attempt."
        )
    },
}


def make_read_only(db: Session) -> None:
    """Make the current transaction read-only, so the database itself refuses
    any write. A read route cannot create, change or delete an award even if a
    bug tried to. The setting ends with the transaction, so it never leaks
    into a pooled connection's next use."""
    db.execute(text("SET TRANSACTION READ ONLY"))


XP_READ_RESPONSES = {
    503: {"description": "XP data is temporarily unavailable; retry after the Retry-After delay."},
}


@router.get(
    "/xp",
    response_model=XpSummaryResponse,
    responses=XP_READ_RESPONSES,
)
def get_my_xp_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.LEARNER)),
):
    """The signed-in learner's XP, level, daily goal and streak.

    Whose data is returned comes only from the access token; the request has no
    way to name another user. Read-only.
    """
    try:
        make_read_only(db)
        return get_xp_summary(db, current_user.id)
    except SQLAlchemyError:
        logger.exception("Could not read the XP summary")
        raise xp_unavailable()


@router.get(
    "/xp/history",
    response_model=XpHistoryResponse,
    responses=XP_READ_RESPONSES,
)
def get_my_xp_history(
    limit: int = Query(
        default=20,
        ge=1,
        le=HISTORY_MAX_LIMIT,
        description="How many of the newest awards to return (1 to 50).",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.LEARNER)),
):
    """The signed-in learner's newest XP awards, newest first. Read-only."""
    try:
        make_read_only(db)
        return XpHistoryResponse(awards=get_recent_awards(db, current_user.id, limit))
    except SQLAlchemyError:
        logger.exception("Could not read the XP history")
        raise xp_unavailable()


def _use_existing_progress(
    db: Session,
    progress: LessonProgress,
    selected_variant: LessonVariant,
    current_time: datetime,
) -> LessonProgress | LessonProgressResponse:
    """What start_lesson does when the learner already has progress."""
    if progress.selected_variant_id is None:
        progress.selected_variant_id = selected_variant.id
        progress.last_activity_at = current_time

        try:
            # Load the database-assigned values and build the answer BEFORE
            # committing; nothing touches the database after the commit.
            db.flush()
            db.refresh(progress)
            response = LessonProgressResponse.model_validate(progress)
            db.commit()
        except Exception:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Unable to select lesson level",
            )

        return response

    if progress.selected_variant_id != selected_variant.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "A different lesson level has already been selected. "
                "Changing levels requires an explicit level-change operation."
            ),
        )

    return progress


@router.post(
    "/lessons/{lesson_id}/start",
    response_model=LessonProgressResponse,
    status_code=status.HTTP_200_OK,
)
def start_lesson(
    lesson_id: UUID,
    request: StartLessonRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.LEARNER)),
):
    lesson_statement = (
        select(Lesson.id)
        .join(Module, Lesson.module_id == Module.id)
        .join(Course, Module.course_id == Course.id)
        .join(LearningPath, Course.learning_path_id == LearningPath.id)
        .where(
            Lesson.id == lesson_id,
            Lesson.is_published.is_(True),
            Module.is_published.is_(True),
            Course.is_published.is_(True),
            LearningPath.is_published.is_(True),
        )
    )

    lesson_exists = db.scalar(lesson_statement)

    if lesson_exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found",
        )

    variant_statement = select(LessonVariant).where(
        LessonVariant.lesson_id == lesson_id,
        LessonVariant.level == request.level,
        LessonVariant.is_published.is_(True),
    )

    selected_variant = db.scalars(variant_statement).first()

    if selected_variant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Published content for the selected level was not found",
        )

    progress_statement = select(LessonProgress).where(
        LessonProgress.user_id == current_user.id,
        LessonProgress.lesson_id == lesson_id,
    )

    progress = db.scalars(progress_statement).first()

    current_time = datetime.now(timezone.utc)

    if progress is not None:
        return _use_existing_progress(db, progress, selected_variant, current_time)

    # Create the progress row without racing a parallel request. If another
    # request of this learner creates it between our check above and this
    # insert, ON CONFLICT DO NOTHING makes the database settle it: we wait for
    # the other transaction, insert nothing, and then use the row it made. (A
    # plain INSERT would hit the unique key and fail.) Only one row is locked,
    # in a single statement, so this cannot deadlock.
    try:
        created = db.execute(
            postgres_insert(LessonProgress)
            .values(
                user_id=current_user.id,
                lesson_id=lesson_id,
                selected_variant_id=selected_variant.id,
                status=LessonProgressStatus.IN_PROGRESS,
                completion_percentage=0,
                started_at=current_time,
                last_activity_at=current_time,
            )
            .on_conflict_do_nothing(constraint="uq_lesson_progress_user_lesson")
            .returning(LessonProgress.id, LessonProgress.created_at, LessonProgress.updated_at)
        ).one_or_none()

        if created is not None:
            # Everything in the answer is known now (the timestamps came back
            # from the INSERT itself), so build it before committing and touch
            # nothing afterwards.
            response = LessonProgressResponse(
                id=created.id,
                lesson_id=lesson_id,
                selected_variant_id=selected_variant.id,
                status=LessonProgressStatus.IN_PROGRESS,
                completion_percentage=0,
                started_at=current_time,
                last_activity_at=current_time,
                completed_at=None,
                created_at=created.created_at,
                updated_at=created.updated_at,
            )
            db.commit()
            return response

        # Lost the race: the winner's row is committed and visible now.
        progress = db.scalars(progress_statement).first()

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to start lesson",
        )

    if progress is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to start lesson",
        )

    return _use_existing_progress(db, progress, selected_variant, current_time)


@router.post(
    "/lessons/{lesson_id}/activities/{block_id}/complete",
    response_model=ActivityCompletionResponse,
    status_code=status.HTTP_200_OK,
    responses=XP_WRITE_RESPONSES,
)
def complete_lesson_activity(
    lesson_id: UUID,
    block_id: UUID,
    request: CompleteActivityRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.LEARNER)),
):
    """Record an activity and pay any XP it earns, in one transaction.

    The progress change and the XP award commit together or not at all. Any
    database error is rolled back and translated by translate_write_error().
    """
    try:
        return _complete_lesson_activity(lesson_id, block_id, request, db, current_user)
    except SQLAlchemyError as error:
        raise translate_write_error(db, error, "record activity progress")


def _complete_lesson_activity(
    lesson_id: UUID,
    block_id: UUID,
    request: CompleteActivityRequest,
    db: Session,
    current_user: User,
):
    # Find this learner's progress and lock the row to serialize
    # concurrent activity submissions for this lesson.
    progress = db.scalar(
        select(LessonProgress)
        .where(
            LessonProgress.user_id == current_user.id,
            LessonProgress.lesson_id == lesson_id,
        )
        .with_for_update()
    )

    if progress is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson progress not found. Start the lesson first.",
        )

    if progress.selected_variant_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A lesson level has not been selected.",
        )

    # The activity must belong to the learner's selected,
    # published variant of this lesson.
    block = db.scalar(
        select(LessonContentBlock)
        .join(
            LessonVariant,
            LessonContentBlock.variant_id == LessonVariant.id,
        )
        .where(
            LessonContentBlock.id == block_id,
            LessonVariant.lesson_id == lesson_id,
            LessonVariant.id == progress.selected_variant_id,
            LessonVariant.is_published.is_(True),
        )
    )

    if block is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Activity not found in the selected lesson level.",
        )

    # Only TEXT and INTERACTIVE activities are supported currently.
    if block.block_type not in (
        ContentBlockType.TEXT,
        ContentBlockType.INTERACTIVE,
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Completion for this activity type is not supported yet.",
        )

    # Find or create the activity progress record.
    activity_progress = db.scalar(
        select(LessonActivityProgress).where(
            LessonActivityProgress.lesson_progress_id == progress.id,
            LessonActivityProgress.content_block_id == block.id,
        )
    )

    if activity_progress is None:
        activity_progress = LessonActivityProgress(
            lesson_progress_id=progress.id,
            content_block_id=block.id,
        )
        db.add(activity_progress)
        db.flush()

    # What was already true before this request. XP is paid only for a change
    # from "not done" to "done" made by this request (the progress row is
    # locked, so no other request can change it meanwhile).
    activity_was_completed = activity_progress.is_completed
    lesson_was_completed = progress.status == LessonProgressStatus.COMPLETED

    content = block.content
    is_correct = None
    explanation = None
    current_time = datetime.now(timezone.utc)

    # Already-completed activities cannot be downgraded or
    # have their attempt count increased by repeated requests.
    if activity_progress.is_completed:
        if block.block_type == ContentBlockType.TEXT:
            if request.answer is not None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Text activities do not accept an answer.",
                )

        elif block.block_type == ContentBlockType.INTERACTIVE:
            if content.get("interaction") != "multiple_choice":
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="This interactive activity type is not supported.",
                )

            if request.answer is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="An answer is required for interactive activities.",
                )

            options = content.get("options")
            correct_answer = content.get("correct_answer")

            if (
                not isinstance(options, list)
                or not all(isinstance(option, str) for option in options)
                or not isinstance(correct_answer, str)
                or correct_answer not in options
            ):
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="The stored activity configuration is invalid.",
                )

            if request.answer not in options:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="The submitted answer is not a valid option.",
                )

            is_correct = request.answer == correct_answer

        if block.block_type == ContentBlockType.INTERACTIVE:
            explanation = content.get("explanation")

    elif block.block_type == ContentBlockType.TEXT:
        if request.answer is not None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Text activities do not accept an answer.",
            )

        activity_progress.is_completed = True
        activity_progress.completed_at = current_time

    elif block.block_type == ContentBlockType.INTERACTIVE:
        if request.answer is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="An answer is required for interactive activities.",
            )

        if content.get("interaction") != "multiple_choice":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="This interactive activity type is not supported.",
            )

        options = content.get("options")
        correct_answer = content.get("correct_answer")

        if (
            not isinstance(options, list)
            or not all(isinstance(option, str) for option in options)
            or not isinstance(correct_answer, str)
            or correct_answer not in options
        ):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="The stored activity configuration is invalid.",
            )

        if request.answer not in options:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="The submitted answer is not a valid option.",
            )

        activity_progress.attempts_count += 1
        is_correct = request.answer == correct_answer
        explanation = content.get("explanation")

        if is_correct:
            activity_progress.is_completed = True
            activity_progress.completed_at = current_time

    # Persist pending activity changes before running count queries.
    db.flush()

    # Recalculate overall lesson completion.
    update_lesson_completion(
        db=db,
        progress=progress,
        current_time=current_time,
    )

    # --- XP -------------------------------------------------------------
    # Rewards are chosen here from stored data (the activity's type and the
    # lesson), never from the request. Each is also protected by the ledger's
    # unique key, so even a repeated or racing request cannot pay twice.
    activity_newly_completed = activity_progress.is_completed and not activity_was_completed
    lesson_newly_completed = (
        progress.status == LessonProgressStatus.COMPLETED and not lesson_was_completed
    )

    if activity_newly_completed or lesson_newly_completed:
        # Lock order is always: lesson progress (taken at the top), then the
        # user. Nothing takes them the other way round, so no deadlock.
        lock_user_for_xp(db, current_user.id)

    total_before = get_total_xp(db, current_user.id)
    paid: list[XpAwardEntry] = []

    if activity_newly_completed:
        entry = award_xp(
            db,
            current_user.id,
            reward_for_activity(block.block_type, content.get("interaction")),
            block.id,
        )
        if entry is not None:
            paid.append(entry)

    if lesson_newly_completed:
        entry = award_xp(db, current_user.id, XpReward.LESSON_COMPLETE, progress.lesson_id)
        if entry is not None:
            paid.append(entry)

    xp_info = award_info(total_before, paid)

    # Build the whole answer from values already in memory BEFORE committing,
    # so that nothing touches the database after the commit.
    response = ActivityCompletionResponse(
        activity_id=block.id,
        is_correct=is_correct,
        is_completed=activity_progress.is_completed,
        attempts_count=activity_progress.attempts_count,
        explanation=explanation,
        lesson_completion_percentage=progress.completion_percentage,
        lesson_status=progress.status,
        xp=xp_info,
    )

    try:
        db.commit()  # progress and XP together

    except SQLAlchemyError:
        raise  # the commit did not happen: rolled back and translated by the caller

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to record activity progress.",
        )

    # The commit succeeded: progress and XP are saved. From here on nothing may
    # use the database, roll back, or answer with an error.
    return response
