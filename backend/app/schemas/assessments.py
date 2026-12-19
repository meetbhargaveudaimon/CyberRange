from uuid import UUID
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.assessment import AssessmentStatus
from app.schemas.xp import AssessmentXpInfo


# -------------------------
# Assessment creation
# -------------------------


class QuestionOptionCreate(BaseModel):
    option_text: str = Field(min_length=1, max_length=1000)
    sequence_order: int = Field(default=1, ge=1)


class AssessmentQuestionCreate(BaseModel):
    question_text: str = Field(min_length=1, max_length=2000)
    explanation: str | None = Field(default=None, max_length=3000)
    points: int = Field(default=1, ge=1)
    sequence_order: int = Field(default=1, ge=1)
    options: list[QuestionOptionCreate] = Field(min_length=2)

    correct_option_index: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_correct_option(self):
        if self.correct_option_index >= len(self.options):
            raise ValueError("Correct option index is out of range")
        return self


class AssessmentCreate(BaseModel):
    lesson_id: UUID
    title: str = Field(min_length=1, max_length=180)
    description: str | None = None
    passing_score: float = Field(default=70.0, ge=0, le=100)
    questions: list[AssessmentQuestionCreate] = Field(min_length=1)


# -------------------------
# Assessment responses
# -------------------------


class QuestionOptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    option_text: str
    sequence_order: int


class AssessmentQuestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    question_text: str
    points: int
    sequence_order: int
    options: list[QuestionOptionResponse]


class AssessmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lesson_id: UUID
    title: str
    description: str | None
    passing_score: float
    status: AssessmentStatus
    questions: list[AssessmentQuestionResponse]


# -------------------------
# Learner submissions
# -------------------------


class AnswerSubmission(BaseModel):
    question_id: UUID
    selected_option_id: UUID


class AssessmentSubmission(BaseModel):
    answers: list[AnswerSubmission] = Field(min_length=1)


# -------------------------
# Assessment results
# -------------------------


class AnswerResult(BaseModel):
    question_id: UUID
    selected_option_id: UUID | None
    is_correct: bool
    points_earned: int
    explanation: str | None


class AssessmentResultResponse(BaseModel):
    attempt_id: UUID
    assessment_id: UUID
    score: float
    total_points: int
    earned_points: int
    passed: bool
    submitted_at: datetime
    answers: list[AnswerResult]
    # Added with XP. Existing fields are unchanged.
    xp: AssessmentXpInfo


class AssessmentAttemptHistoryItem(BaseModel):
    attempt_id: UUID
    assessment_id: UUID
    assessment_title: str
    score: float
    total_points: int
    earned_points: int
    passed: bool
    submitted_at: datetime


class AssessmentAttemptHistoryResponse(BaseModel):
    attempts: list[AssessmentAttemptHistoryItem]
    total_attempts: int
