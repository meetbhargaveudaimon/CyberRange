import enum
import uuid

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class LessonProgressStatus(str, enum.Enum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class LessonProgress(Base):
    __tablename__ = "lesson_progress"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "lesson_id",
            name="uq_lesson_progress_user_lesson",
        ),
        CheckConstraint(
            "completion_percentage >= 0 AND completion_percentage <= 100",
            name="ck_lesson_progress_percentage",
        ),
        CheckConstraint(
            "status != 'completed' OR "
            "(completed_at IS NOT NULL AND completion_percentage = 100)",
            name="ck_lesson_progress_completed",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    lesson_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lessons.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    selected_variant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lesson_variants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    status: Mapped[LessonProgressStatus] = mapped_column(
        Enum(
            LessonProgressStatus,
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
            native_enum=False,
            create_constraint=True,
        ),
        default=LessonProgressStatus.NOT_STARTED,
        nullable=False,
    )

    completion_percentage: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_activity_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user: Mapped["User"] = relationship(
        back_populates="lesson_progress",
    )

    lesson: Mapped["Lesson"] = relationship(
        back_populates="progress_records",
    )

    selected_variant: Mapped["LessonVariant | None"] = relationship(
        back_populates="selected_progress_records",
    )

    activity_records: Mapped[list["LessonActivityProgress"]] = relationship(
        back_populates="lesson_progress",
        cascade="all, delete-orphan",
    )


class LessonActivityProgress(Base):
    __tablename__ = "lesson_activity_progress"

    __table_args__ = (
        UniqueConstraint(
            "lesson_progress_id",
            "content_block_id",
            name="uq_lesson_activity_progress_block",
        ),
        CheckConstraint(
            "attempts_count >= 0",
            name="ck_lesson_activity_attempts_count",
        ),
        CheckConstraint(
            "is_completed = false OR completed_at IS NOT NULL",
            name="ck_lesson_activity_completed",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    lesson_progress_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lesson_progress.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    content_block_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lesson_content_blocks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    is_completed: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
    )

    attempts_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    lesson_progress: Mapped["LessonProgress"] = relationship(
        back_populates="activity_records",
    )

    content_block: Mapped["LessonContentBlock"] = relationship(
        back_populates="progress_records",
    )
