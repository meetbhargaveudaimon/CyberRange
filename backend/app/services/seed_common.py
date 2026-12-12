"""Helpers shared by the seed commands."""

import sys
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

# Registers every model so relationship names resolve (see seed_learning.py).
import app.db.base  # noqa: F401
from app.models.learning import Course, LearningPath, Module
from app.services.db_locks import SEED_RUN_LOCK, LockUnavailable, exclusive_run


# The learning path and course that hold the demo journey.
PATH_SLUG = "ethical-hacking"
COURSE_SLUG = "cybersecurity-foundations"


class SeedError(RuntimeError):
    """A seed cannot continue because something it depends on is missing."""


def find_module(
    db: Session,
    module_title: str,
    path_slug: str = PATH_SLUG,
    course_slug: str = COURSE_SLUG,
) -> Module:
    """Find a module by path slug, course slug and title (never by its UUID).

    UUIDs are generated per database, so the same seed must locate rows by
    values that are identical in every database.
    """
    module = db.scalar(
        select(Module)
        .join(Course, Module.course_id == Course.id)
        .join(LearningPath, Course.learning_path_id == LearningPath.id)
        .where(
            LearningPath.slug == path_slug,
            Course.slug == course_slug,
            Module.title == module_title,
        )
    )

    if module is None:
        raise SeedError(
            f"Module '{module_title}' was not found in course '{course_slug}'. "
            "Run the learning-path and curriculum seeds first "
            "(python -m app.services.seed_all runs everything in order)."
        )

    return module


def run_command(command: Callable[[], None]) -> None:
    """Run a seed as a command: one process at a time, clear one-line errors.

    A PostgreSQL advisory lock stops two seed commands from running together.
    The seeds look rows up and insert the missing ones, and the database has no
    unique constraints on these tables, so two overlapping runs could both
    decide a row is missing and both insert it. A second command refuses at
    once instead of waiting. Calling a seed function directly, without this
    wrapper, is not protected.
    """
    try:
        with exclusive_run(SEED_RUN_LOCK):
            command()
    except LockUnavailable:
        print(
            "Error: another seed command is already running. Nothing was "
            "changed. Wait for it to finish, then run this again.",
            file=sys.stderr,
        )
        raise SystemExit(1)
    except SeedError as error:
        print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(1)
