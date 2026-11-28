from uuid import UUID
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.lesson_content import ContentLevel, ContentBlockType


class LessonContentBlockResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    block_type: ContentBlockType
    title: str | None
    content: dict[str, Any]
    sequence_order: int


class LessonVariantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    level: ContentLevel
    estimated_minutes: int
    content_blocks: list[LessonContentBlockResponse]


class LessonHierarchyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str


class LessonResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    slug: str
    short_description: str
    estimated_minutes: int

    module: LessonHierarchyResponse
    course: LessonHierarchyResponse
    learning_path: LessonHierarchyResponse

    variants: list[LessonVariantResponse]


class LessonVariantDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    level: ContentLevel
    estimated_minutes: int
    content_blocks: list[LessonContentBlockResponse]
