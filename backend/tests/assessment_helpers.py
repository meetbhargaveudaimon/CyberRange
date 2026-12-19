"""Shared helpers for tests that submit assessments.

Not a test module. Imported the same way conftest.py imports ``safeguards``.
"""

import uuid
from dataclasses import dataclass

from fastapi.testclient import TestClient
from sqlalchemy import func, select, update

from app.db.session import SessionLocal
from app.models.assessment import (
    Assessment,
    AssessmentAttempt,
    AssessmentQuestion,
    AssessmentStatus,
    QuestionOption,
)

API = "/api/v1/assessments"

# The response fields that existed before XP. They must never change.
ORIGINAL_RESULT_FIELDS = {
    "attempt_id",
    "assessment_id",
    "score",
    "total_points",
    "earned_points",
    "passed",
    "submitted_at",
    "answers",
}
ORIGINAL_ANSWER_FIELDS = {
    "question_id",
    "selected_option_id",
    "is_correct",
    "points_earned",
    "explanation",
}


@dataclass(frozen=True)
class Question:
    id: uuid.UUID
    points: int
    correct_option_id: uuid.UUID
    wrong_option_id: uuid.UUID
    option_ids: tuple[uuid.UUID, ...]


@dataclass(frozen=True)
class AssessmentData:
    id: uuid.UUID
    title: str
    passing_score: float
    questions: tuple[Question, ...]

    def answers(self, correct: int) -> list[dict]:
        """An answer for every question; the first ``correct`` are right."""
        return [
            {
                "question_id": str(q.id),
                "selected_option_id": str(
                    q.correct_option_id if index < correct else q.wrong_option_id
                ),
            }
            for index, q in enumerate(self.questions)
        ]

    def body(self, correct: int) -> dict:
        return {"answers": self.answers(correct)}

    @property
    def all_right(self) -> dict:
        return self.body(len(self.questions))

    @property
    def all_wrong(self) -> dict:
        return self.body(0)


def load_assessments() -> list[AssessmentData]:
    """Every assessment in the database with its questions, in a stable order."""
    result = []
    with SessionLocal() as db:
        for assessment in db.scalars(select(Assessment).order_by(Assessment.title, Assessment.id)):
            questions = []
            for question in db.scalars(
                select(AssessmentQuestion)
                .where(AssessmentQuestion.assessment_id == assessment.id)
                .order_by(AssessmentQuestion.sequence_order)
            ):
                options = list(
                    db.scalars(
                        select(QuestionOption)
                        .where(QuestionOption.question_id == question.id)
                        .order_by(QuestionOption.sequence_order)
                    )
                )
                correct = next(o for o in options if o.is_correct)
                wrong = next(o for o in options if not o.is_correct)
                questions.append(
                    Question(
                        question.id,
                        question.points,
                        correct.id,
                        wrong.id,
                        tuple(o.id for o in options),
                    )
                )
            result.append(
                AssessmentData(
                    assessment.id, assessment.title, assessment.passing_score, tuple(questions)
                )
            )
    return result


def set_passing_score(assessment_id: uuid.UUID, score: float) -> None:
    with SessionLocal() as db:
        db.execute(update(Assessment).where(Assessment.id == assessment_id).values(passing_score=score))
        db.commit()


def set_status(assessment_id: uuid.UUID, assessment_status: AssessmentStatus) -> None:
    with SessionLocal() as db:
        db.execute(
            update(Assessment).where(Assessment.id == assessment_id).values(status=assessment_status)
        )
        db.commit()


def submit(client: TestClient, headers, assessment_id, body: dict):
    return client.post(f"{API}/{assessment_id}/submit", json=body, headers=headers)


def attempt_count(user_id=None, assessment_id=None) -> int:
    with SessionLocal() as db:
        statement = select(func.count()).select_from(AssessmentAttempt)
        if user_id is not None:
            statement = statement.where(AssessmentAttempt.user_id == user_id)
        if assessment_id is not None:
            statement = statement.where(AssessmentAttempt.assessment_id == assessment_id)
        return db.scalar(statement)
