"""Shared helpers for tests that call the lesson-progress routes.

Not a test module (no ``test_`` prefix). Imported the same way conftest.py
imports ``safeguards``.
"""

import threading
import uuid
from dataclasses import dataclass

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models.learning import Lesson
from app.models.lesson_content import (
    ContentBlockType,
    ContentLevel,
    LessonContentBlock,
    LessonVariant,
)
from app.models.user import User, UserRole

API = "/api/v1/progress"


def make_user(
    role: UserRole = UserRole.LEARNER, is_active: bool = True
) -> tuple[uuid.UUID, dict[str, str]]:
    """Insert a user; return (id, Authorization headers carrying a real token)."""
    with SessionLocal() as db:
        user = User(
            email=f"{role.value}-{uuid.uuid4().hex[:8]}@example.com",
            full_name="Progress Test User",
            password_hash="not-a-real-hash",
            role=role,
            is_active=is_active,
        )
        db.add(user)
        db.commit()
        user_id = user.id
    return user_id, {"Authorization": f"Bearer {create_access_token(str(user_id))}"}


@dataclass(frozen=True)
class Block:
    id: uuid.UUID
    block_type: ContentBlockType
    content: dict
    title: str | None

    @property
    def is_text(self) -> bool:
        return self.block_type == ContentBlockType.TEXT

    @property
    def correct_answer(self) -> str:
        return self.content["correct_answer"]

    @property
    def wrong_answer(self) -> str:
        return next(o for o in self.content["options"] if o != self.correct_answer)


def lesson_ids() -> list[uuid.UUID]:
    with SessionLocal() as db:
        return list(db.scalars(select(Lesson.id).order_by(Lesson.title, Lesson.id)))


def blocks_of(lesson_id: uuid.UUID, level: ContentLevel = ContentLevel.BEGINNER) -> list[Block]:
    """The content blocks of one lesson level, in lesson order."""
    with SessionLocal() as db:
        rows = db.scalars(
            select(LessonContentBlock)
            .join(LessonVariant, LessonContentBlock.variant_id == LessonVariant.id)
            .where(LessonVariant.lesson_id == lesson_id, LessonVariant.level == level)
            .order_by(LessonContentBlock.sequence_order)
        ).all()
        return [Block(b.id, b.block_type, dict(b.content), b.title) for b in rows]


def variant_id_of(lesson_id: uuid.UUID, level: ContentLevel) -> uuid.UUID:
    with SessionLocal() as db:
        return db.scalar(
            select(LessonVariant.id).where(
                LessonVariant.lesson_id == lesson_id, LessonVariant.level == level
            )
        )


def start(client: TestClient, headers, lesson_id, level: str = "beginner"):
    return client.post(
        f"{API}/lessons/{lesson_id}/start", json={"level": level}, headers=headers
    )


def complete(client: TestClient, headers, lesson_id, block_id, answer: str | None = None, **extra):
    body = {} if answer is None else {"answer": answer}
    body.update(extra)
    return client.post(
        f"{API}/lessons/{lesson_id}/activities/{block_id}/complete",
        json=body,
        headers=headers,
    )


def run_in_threads(count: int, work):
    """Run ``work(index)`` in ``count`` threads released together; return results.

    Each thread builds its own TestClient. Exceptions are returned, not raised,
    so a failing thread cannot hide the others.
    """
    barrier = threading.Barrier(count)
    results: list = [None] * count

    def runner(index: int) -> None:
        try:
            client = TestClient(app)
            barrier.wait(30)
            results[index] = work(client, index)
        except BaseException as error:  # noqa: BLE001 - reported to the test
            results[index] = error

    threads = [threading.Thread(target=runner, args=(i,)) for i in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(60)
    return results
