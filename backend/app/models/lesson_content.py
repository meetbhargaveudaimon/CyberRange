import enum
import uuid

from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    JSON,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class ContentLevel(str, enum.Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class ContentBlockType(str, enum.Enum):
    TEXT = "text"
    CODE = "code"
    IMAGE = "image"
    VIDEO = "video"
    INTERACTIVE = "interactive"
    TERMINAL = "terminal"
    CALLOUT = "callout"


class LessonVariant(Base):
    __tablename__ = "lesson_variants"

    __table_args__ = (
        UniqueConstraint(
            "lesson_id",
            "level",
            name="uq_lesson_variant_level",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )

    lesson_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lessons.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    level: Mapped[ContentLevel] = mapped_column(
        Enum(
            ContentLevel,
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
            native_enum=False,
            create_constraint=True,
        ),
        nullable=False,
    )

    estimated_minutes: Mapped[int] = mapped_column(
        Integer,
        default=10,
        nullable=False,
    )

    is_published: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    lesson: Mapped["Lesson"] = relationship(
        back_populates="variants",
    )

    content_blocks: Mapped[list["LessonContentBlock"]] = relationship(
        back_populates="variant",
        cascade="all, delete-orphan",
        order_by="LessonContentBlock.sequence_order",
    )

    selected_progress_records: Mapped[list["LessonProgress"]] = relationship(
        back_populates="selected_variant",
    )


class LessonContentBlock(Base):
    __tablename__ = "lesson_content_blocks"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )

    variant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lesson_variants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    block_type: Mapped[ContentBlockType] = mapped_column(
        Enum(
            ContentBlockType,
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
            native_enum=False,
            create_constraint=True,
        ),
        nullable=False,
    )

    title: Mapped[str | None] = mapped_column(
        String(180),
        nullable=True,
    )

    content: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    sequence_order: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    variant: Mapped["LessonVariant"] = relationship(
        back_populates="content_blocks",
    )

    progress_records: Mapped[list["LessonActivityProgress"]] = relationship(
        back_populates="content_block",
    )
