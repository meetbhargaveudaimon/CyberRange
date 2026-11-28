from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_roles
from app.models.learning import Course, LearningPath, Lesson, Module
from app.models.lesson_content import LessonVariant
from app.models.progress import LessonProgress, LessonProgressStatus
from app.models.user import User, UserRole
from app.schemas.progress import (
    LessonProgressResponse,
    StartLessonRequest,
)


router = APIRouter(
    prefix="/progress",
    tags=["Progress"],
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
