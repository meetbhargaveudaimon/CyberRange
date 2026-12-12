"""Run every seed in dependency order. Safe to run more than once."""

# Registers every model so relationship names resolve (see seed_learning.py).
import app.db.base  # noqa: F401
from app.services.seed_assessments import seed_assessments
from app.services.seed_common import run_command
from app.services.seed_curriculum import seed_curriculum
from app.services.seed_learning import seed_learning_paths
from app.services.seed_lessons import seed_lessons


def seed_all():
    seed_learning_paths()
    seed_curriculum()
    seed_lessons()
    seed_assessments()


if __name__ == "__main__":
    run_command(seed_all)
