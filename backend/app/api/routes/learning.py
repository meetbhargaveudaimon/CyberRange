from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_db
from app.models.learning import Course, LearningPath


router = APIRouter(
    prefix="/learning-paths",
    tags=["Learning Paths"],
)


@router.get("/")
def list_learning_paths(
    db: Session = Depends(get_db),
):
    statement = (
        select(LearningPath)
        .where(LearningPath.is_published.is_(True))
        .order_by(LearningPath.created_at.desc())
    )

    learning_paths = db.scalars(statement).all()

    return [
        {
            "id": str(path.id),
            "title": path.title,
            "slug": path.slug,
            "description": path.description,
            "level": path.level.value,
            "estimated_hours": path.estimated_hours,
        }
        for path in learning_paths
    ]


@router.get("/{path_id}")
def get_learning_path(
    path_id: UUID,
    db: Session = Depends(get_db),
):
    statement = (
        select(LearningPath)
        .options(selectinload(LearningPath.courses).selectinload(Course.modules))
        .where(
            LearningPath.id == path_id,
            LearningPath.is_published.is_(True),
        )
    )

    path = db.scalar(statement)

    if path is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Learning path not found",
        )

    return {
        "id": str(path.id),
        "title": path.title,
        "slug": path.slug,
        "description": path.description,
        "level": path.level.value,
        "estimated_hours": path.estimated_hours,
        "courses": [
            {
                "id": str(course.id),
                "title": course.title,
                "slug": course.slug,
                "description": course.description,
                "sequence_order": course.sequence_order,
                "modules": [
                    {
                        "id": str(module.id),
                        "title": module.title,
                        "description": module.description,
                        "sequence_order": module.sequence_order,
                        "estimated_minutes": module.estimated_minutes,
                    }
                    for module in course.modules
                    if module.is_published
                ],
            }
            for course in path.courses
            if course.is_published
        ],
    }
