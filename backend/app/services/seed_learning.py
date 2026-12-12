from sqlalchemy import select

# Importing app.db.base registers every model. SQLAlchemy resolves relationship
# names such as "LessonProgress" only if their classes have been imported, and
# this script would otherwise import just some of them.
import app.db.base  # noqa: F401
from app.db.session import SessionLocal
from app.models.learning import LearningPath, LearningPathLevel
from app.services.seed_common import run_command


LEARNING_PATHS = [
    {
        "title": "Ethical Hacking & Penetration Testing",
        "slug": "ethical-hacking",
        "description": (
            "Learn ethical hacking through networking, reconnaissance, "
            "vulnerability assessment, controlled penetration testing, "
            "and professional security reporting."
        ),
        "level": LearningPathLevel.BEGINNER,
        "estimated_hours": 80,
    },
    {
        "title": "Defensive Security & SOC",
        "slug": "defensive-security",
        "description": (
            "Develop defensive cybersecurity skills through security "
            "monitoring, log analysis, threat detection, incident response, "
            "and system hardening."
        ),
        "level": LearningPathLevel.BEGINNER,
        "estimated_hours": 75,
    },
]


def seed_learning_paths():
    with SessionLocal() as db:
        for path_data in LEARNING_PATHS:
            existing_path = db.scalar(
                select(LearningPath).where(LearningPath.slug == path_data["slug"])
            )

            if existing_path:
                print(f"Already exists: {path_data['title']}")
                continue

            learning_path = LearningPath(
                **path_data,
                is_published=True,
            )

            db.add(learning_path)
            print(f"Added: {path_data['title']}")

        db.commit()
        print("Learning path seeding completed.")


if __name__ == "__main__":
    run_command(seed_learning_paths)
