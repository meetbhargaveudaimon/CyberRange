from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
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
        if progress.selected_variant_id is None:
            progress.selected_variant_id = selected_variant.id
            progress.last_activity_at = current_time

            try:
                db.commit()
                db.refresh(progress)
            except Exception:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Unable to select lesson level",
                )

            return progress

        if progress.selected_variant_id != selected_variant.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "A different lesson level has already been selected. "
                    "Changing levels requires an explicit level-change operation."
                ),
            )

        return progress

    progress = LessonProgress(
        user_id=current_user.id,
        lesson_id=lesson_id,
        selected_variant_id=selected_variant.id,
        status=LessonProgressStatus.IN_PROGRESS,
        completion_percentage=0,
        started_at=current_time,
        last_activity_at=current_time,
    )

    db.add(progress)

    try:
        db.commit()
        db.refresh(progress)

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to start lesson",
        )

    return progress


@router.post(
    "/lessons/{lesson_id}/activities/{block_id}/complete",
    response_model=ActivityCompletionResponse,
    status_code=status.HTTP_200_OK,
)
def complete_lesson_activity(
    lesson_id: UUID,
    block_id: UUID,
    request: CompleteActivityRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.LEARNER)),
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

    try:
        db.commit()
        db.refresh(activity_progress)
        db.refresh(progress)

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to record activity progress.",
        )

    return ActivityCompletionResponse(
        activity_id=block.id,
        is_correct=is_correct,
        is_completed=activity_progress.is_completed,
        attempts_count=activity_progress.attempts_count,
        explanation=explanation,
        lesson_completion_percentage=progress.completion_percentage,
        lesson_status=progress.status,
    )
