from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.lesson_content import ContentLevel
from app.models.progress import LessonProgressStatus
from app.schemas.xp import XpAwardInfo


class StartLessonRequest(BaseModel):
    level: ContentLevel


class CompleteActivityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: str | None = Field(default=None, min_length=1, max_length=1000)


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


class ActivityCompletionResponse(BaseModel):
    activity_id: UUID
    is_correct: bool | None
    is_completed: bool
    attempts_count: int
    explanation: str | None
    lesson_completion_percentage: int
    lesson_status: LessonProgressStatus
    # Added with XP. What this request earned; awarded is 0 on repeats, wrong
    # answers and anything else that pays nothing. Existing fields are unchanged.
    xp: XpAwardInfo
