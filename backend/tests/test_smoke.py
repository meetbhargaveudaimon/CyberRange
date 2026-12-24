"""Checks that need no database."""

import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy.orm import configure_mappers

BACKEND_DIR = Path(__file__).resolve().parents[1]

EXPECTED_TABLES = {
    "users",
    "learning_paths",
    "courses",
    "modules",
    "lessons",
    "lesson_variants",
    "lesson_content_blocks",
    "assessments",
    "assessment_questions",
    "question_options",
    "assessment_attempts",
    "attempt_answers",
    "lesson_progress",
    "lesson_activity_progress",
    "xp_awards",
    "skills",
    "skill_prerequisites",
    "module_skills",
    "learning_path_courses",
    "learner_profiles",
    "learner_path_interests",
}


def test_app_imports_and_mappers_configure():
    import app.main  # noqa: F401

    configure_mappers()


def test_metadata_contains_every_table():
    from app.db.base import Base

    assert set(Base.metadata.tables) == EXPECTED_TABLES


# Each command-line module is imported alone, in a fresh interpreter, because
# the test process above has already loaded every model. This is the
# regression test for the seed failure where a script that imported only some
# models could not configure its relationships.
COMMAND_MODULES = [
    "app.services.seed_learning",
    "app.services.seed_curriculum",
    "app.services.seed_lessons",
    "app.services.seed_assessments",
    "app.services.seed_all",
    "app.services.create_admin",
]


@pytest.mark.parametrize("module", COMMAND_MODULES)
def test_command_module_registers_every_model(module):
    code = (
        f"import {module}\n"
        "from sqlalchemy.orm import configure_mappers\n"
        "configure_mappers()\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr[-600:]
