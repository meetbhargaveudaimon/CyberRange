from sqlalchemy import select

# Registers every model so relationship names resolve (see seed_learning.py).
import app.db.base  # noqa: F401
from app.db.session import SessionLocal
from app.models.assessment import (
    Assessment,
    AssessmentQuestion,
    AssessmentStatus,
    QuestionOption,
)
from app.models.learning import Lesson
from app.services.seed_common import SeedError, find_module, run_command
from app.services.seed_demo_content import DEMO_ASSESSMENTS


def build_assessment(lesson: Lesson, spec: dict) -> Assessment:
    """Build a published assessment from its data.

    A question needs at least two options and exactly one correct option, the
    same rules the API applies when an assessment is published.
    """
    assessment = Assessment(
        lesson_id=lesson.id,
        title=spec["title"],
        description=spec["description"],
        passing_score=spec["passing_score"],
        status=AssessmentStatus.PUBLISHED,
    )

    for question_order, question_data in enumerate(spec["questions"], start=1):
        options = question_data["options"]
        correct_count = options.count(question_data["correct"])

        if len(options) < 2 or correct_count != 1:
            raise SeedError(
                f"Question {question_order} of '{spec['title']}' needs at "
                "least two options and exactly one correct option."
            )

        question = AssessmentQuestion(
            question_text=question_data["question_text"],
            explanation=question_data["explanation"],
            points=question_data["points"],
            sequence_order=question_order,
        )

        for option_order, option_text in enumerate(options, start=1):
            question.options.append(
                QuestionOption(
                    option_text=option_text,
                    is_correct=(option_text == question_data["correct"]),
                    sequence_order=option_order,
                )
            )

        assessment.questions.append(question)

    return assessment


def seed_assessments():
    with SessionLocal() as db:
        try:
            for spec in DEMO_ASSESSMENTS:
                module = find_module(db, spec["module_title"])

                lesson = db.scalar(
                    select(Lesson).where(
                        Lesson.module_id == module.id,
                        Lesson.slug == spec["lesson_slug"],
                    )
                )

                if lesson is None:
                    raise SeedError(
                        f"Lesson '{spec['lesson_slug']}' was not found. "
                        "Run the lesson seed first."
                    )

                existing = db.scalar(
                    select(Assessment).where(
                        Assessment.lesson_id == lesson.id,
                        Assessment.title == spec["title"],
                    )
                )

                if existing:
                    print(f"Assessment already exists: {spec['title']}")
                    continue

                db.add(build_assessment(lesson, spec))
                print(f"Added assessment: {spec['title']}")

            db.commit()
            print("Assessment seeding completed.")

        except Exception:
            db.rollback()
            raise


if __name__ == "__main__":
    run_command(seed_assessments)
