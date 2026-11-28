from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.learning import Course, LearningPath, Lesson, Module
from app.models.lesson_content import (
    ContentBlockType,
    ContentLevel,
    LessonContentBlock,
    LessonVariant,
)
from app.schemas.lessons import (
    LessonResponse,
    LessonVariantDetailResponse,
)


router = APIRouter(
    prefix="/lessons",
    tags=["Lessons"],
)


def sanitize_block_content(block: LessonContentBlock) -> dict:
    content = dict(block.content)

    if block.block_type == ContentBlockType.INTERACTIVE:
        content.pop("correct_answer", None)
        content.pop("explanation", None)

    return {
        "id": str(block.id),
        "block_type": block.block_type.value,
        "title": block.title,
        "content": content,
        "sequence_order": block.sequence_order,
    }


@router.get(
    "/{lesson_id}",
    response_model=LessonResponse,
)
def get_lesson(
    lesson_id: UUID,
    db: Session = Depends(get_db),
):
    statement = (
        select(Lesson, Module, Course, LearningPath)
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

    result = db.execute(statement).first()

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found",
        )

    lesson, module, course, learning_path = result

    variants_statement = select(LessonVariant).where(
        LessonVariant.lesson_id == lesson.id,
        LessonVariant.is_published.is_(True),
    )

    variants = list(db.scalars(variants_statement).all())

    level_order = {
        "beginner": 1,
        "intermediate": 2,
        "advanced": 3,
    }

    variants.sort(key=lambda variant: level_order[variant.level.value])

    variant_ids = [variant.id for variant in variants]

    content_blocks = []

    if variant_ids:
        blocks_statement = (
            select(LessonContentBlock)
            .where(LessonContentBlock.variant_id.in_(variant_ids))
            .order_by(
                LessonContentBlock.sequence_order,
                LessonContentBlock.created_at,
            )
        )

        content_blocks = db.scalars(blocks_statement).all()

    blocks_by_variant = {variant.id: [] for variant in variants}

    for block in content_blocks:
        blocks_by_variant[block.variant_id].append(sanitize_block_content(block))

    return {
        "id": str(lesson.id),
        "title": lesson.title,
        "slug": lesson.slug,
        "short_description": lesson.short_description,
        "estimated_minutes": lesson.estimated_minutes,
        "module": {
            "id": str(module.id),
            "title": module.title,
        },
        "course": {
            "id": str(course.id),
            "title": course.title,
        },
        "learning_path": {
            "id": str(learning_path.id),
            "title": learning_path.title,
        },
        "variants": [
            {
                "id": str(variant.id),
                "level": variant.level.value,
                "estimated_minutes": variant.estimated_minutes,
                "content_blocks": blocks_by_variant[variant.id],
            }
            for variant in variants
        ],
    }


@router.get(
    "/{lesson_id}/content",
    response_model=LessonVariantDetailResponse,
)
def get_lesson_content(
    lesson_id: UUID,
    level: ContentLevel,
    db: Session = Depends(get_db),
):
    statement = (
        select(LessonVariant)
        .join(Lesson, LessonVariant.lesson_id == Lesson.id)
        .join(Module, Lesson.module_id == Module.id)
        .join(Course, Module.course_id == Course.id)
        .join(LearningPath, Course.learning_path_id == LearningPath.id)
        .where(
            Lesson.id == lesson_id,
            Lesson.is_published.is_(True),
            Module.is_published.is_(True),
            Course.is_published.is_(True),
            LearningPath.is_published.is_(True),
            LessonVariant.level == level,
            LessonVariant.is_published.is_(True),
        )
    )

    variant = db.scalars(statement).first()

    if variant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson variant not found",
        )

    blocks_statement = (
        select(LessonContentBlock)
        .where(LessonContentBlock.variant_id == variant.id)
        .order_by(
            LessonContentBlock.sequence_order,
            LessonContentBlock.created_at,
        )
    )

    blocks = db.scalars(blocks_statement).all()

    return {
        "id": str(variant.id),
        "level": variant.level.value,
        "estimated_minutes": variant.estimated_minutes,
        "content_blocks": [sanitize_block_content(block) for block in blocks],
    }
