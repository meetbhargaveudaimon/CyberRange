from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.lesson_content import ContentLevel
from app.models.progress import LessonProgressStatus


class StartLessonRequest(BaseModel):
    level: ContentLevel


class LessonProgressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lesson_id: UUID
    selected_variant_id: UUID | None
    status: LessonProgressStatus
    completion_percentage: int

    started_at: datetime | None
    last_activity_at: datetime | None
    completed_at: datetime | None

    created_at: datetime
    updated_at: datetime


class LessonProgressSummaryResponse(BaseModel):
    total_lessons: int
    not_started: int
    in_progress: int
    completed: int
    average_completion_percentage: float
