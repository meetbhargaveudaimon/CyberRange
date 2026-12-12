"""Seed behaviour against a real database (a migrated database ending in _test)."""

import pytest
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.assessment import Assessment, AssessmentStatus
from app.models.learning import Lesson, Module
from app.models.lesson_content import (
    ContentBlockType,
    ContentLevel,
    LessonContentBlock,
    LessonVariant,
)
from app.services.seed_all import seed_all
from app.services.seed_common import SeedError, find_module, run_command
from app.services.seed_curriculum import seed_curriculum
from app.services.seed_learning import seed_learning_paths
from app.services.seed_lessons import LESSON_SLUG, seed_lessons

pytestmark = pytest.mark.db

EXPECTED_AFTER_SEEDING = {
    "learning_paths": 2,
    "courses": 5,
    "modules": 21,
    "lessons": 6,
    "lesson_variants": 18,
    "lesson_content_blocks": 54,
    "assessments": 2,
    "assessment_questions": 10,
    "question_options": 40,
}


def test_seeds_populate_an_empty_database(table_counts):
    seed_all()

    counts = table_counts()

    for table, expected in EXPECTED_AFTER_SEEDING.items():
        assert counts[table] == expected, table


def test_running_the_seeds_twice_creates_no_duplicates(table_counts):
    seed_all()
    first = table_counts()

    seed_all()
    second = table_counts()

    assert second == first


def test_existing_content_is_preserved(table_counts):
    seed_learning_paths()
    seed_curriculum()

    with SessionLocal() as db:
        module = find_module(db, "Computer Fundamentals")

        # A lesson that already exists, edited in place, as in a real database.
        existing = Lesson(
            module_id=module.id,
            title="Edited title",
            slug=LESSON_SLUG,
            short_description="Edited description",
            content="Edited content",
            sequence_order=1,
            estimated_minutes=99,
            is_published=True,
        )
        db.add(existing)
        db.flush()

        variant = LessonVariant(
            lesson_id=existing.id,
            level=ContentLevel.BEGINNER,
            estimated_minutes=99,
            is_published=True,
        )
        db.add(variant)
        db.flush()

        db.add(
            LessonContentBlock(
                variant_id=variant.id,
                block_type=ContentBlockType.TEXT,
                title="Edited block",
                content={"body": "Edited body"},
                sequence_order=1,
            )
        )

        # Content the seeds know nothing about.
        custom = Module(
            course_id=module.course_id,
            title="My Own Module",
            description="Added by hand",
            sequence_order=50,
            is_published=True,
        )
        db.add(custom)
        db.commit()
        existing_id = existing.id

    modules_before = table_counts()["modules"]

    seed_all()
    seed_all()

    with SessionLocal() as db:
        lessons = db.scalars(
            select(Lesson).where(Lesson.slug == LESSON_SLUG)
        ).all()

        assert [lesson.id for lesson in lessons] == [existing_id]
        assert lessons[0].title == "Edited title"
        assert lessons[0].estimated_minutes == 99

        beginner_blocks = db.scalars(
            select(LessonContentBlock)
            .join(LessonVariant)
            .where(
                LessonVariant.lesson_id == existing_id,
                LessonVariant.level == ContentLevel.BEGINNER,
            )
            .order_by(LessonContentBlock.sequence_order)
        ).all()

        # Block 1 keeps its edited content. Blocks 2 and 3 were missing and are added.
        assert beginner_blocks[0].title == "Edited block"
        assert beginner_blocks[0].content == {"body": "Edited body"}
        assert [b.sequence_order for b in beginner_blocks] == [1, 2, 3]

        assert db.scalar(select(Module).where(Module.title == "My Own Module"))

    assert table_counts()["modules"] == modules_before


def test_seeded_assessments_are_published_and_valid(clean_db):
    seed_all()

    with SessionLocal() as db:
        assessments = db.scalars(select(Assessment)).all()

        assert len(assessments) == 2

        for assessment in assessments:
            assert assessment.status == AssessmentStatus.PUBLISHED
            assert assessment.questions

            for question in assessment.questions:
                assert len(question.options) >= 2
                assert sum(option.is_correct for option in question.options) == 1


def test_lessons_seed_without_curriculum_fails_with_a_clear_message(clean_db):
    with pytest.raises(SeedError, match="Run the learning-path and curriculum"):
        seed_lessons()

    with pytest.raises(SystemExit) as stopped:
        run_command(seed_lessons)

    assert stopped.value.code == 1
