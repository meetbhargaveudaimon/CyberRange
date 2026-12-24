import enum
import uuid

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


from app.models.lesson_content import LessonVariant
from app.models.assessment import Assessment
from app.models.curriculum import LearningPathCourse, ModuleSkill


class LearningPathLevel(str, enum.Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class LearningPathKind(str, enum.Enum):
    SPECIALISATION = "specialisation"
    FOUNDATION = "foundation"


class ModuleKind(str, enum.Enum):
    CORE = "core"
    OPTIONAL = "optional"
    CHALLENGE = "challenge"


class LearningPath(Base):
    __tablename__ = "learning_paths"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    title: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        unique=True,
    )

    slug: Mapped[str] = mapped_column(
        String(170),
        nullable=False,
        unique=True,
        index=True,
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    level: Mapped[LearningPathLevel] = mapped_column(
        Enum(
            LearningPathLevel,
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
            native_enum=False,
            create_constraint=True,
        ),
        default=LearningPathLevel.BEGINNER,
        nullable=False,
    )

    # Pathway kind decides how availability is computed (docs/curriculum/02).
    kind: Mapped[LearningPathKind] = mapped_column(
        Enum(
            LearningPathKind,
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
            native_enum=False,
            create_constraint=True,
            name="ck_learning_paths_kind",
        ),
        default=LearningPathKind.SPECIALISATION,
        server_default="specialisation",
        nullable=False,
    )

    estimated_hours: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    is_published: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    courses: Mapped[list["Course"]] = relationship(
        back_populates="learning_path",
        cascade="all, delete-orphan",
    )

    placements: Mapped[list["LearningPathCourse"]] = relationship(
        back_populates="learning_path",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="LearningPathCourse.sequence_order",
    )


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    learning_path_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("learning_paths.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    title: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    slug: Mapped[str] = mapped_column(
        String(170),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    sequence_order: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
    )

    is_published: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    learning_path: Mapped["LearningPath"] = relationship(
        back_populates="courses",
    )

    modules: Mapped[list["Module"]] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="Module.sequence_order",
    )

    placements: Mapped[list["LearningPathCourse"]] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Module(Base):
    __tablename__ = "modules"

    __table_args__ = (
        # Unique within a course when set. A NULL slug never collides.
        UniqueConstraint(
            "course_id",
            "slug",
            name="uq_modules_course_slug",
        ),
        CheckConstraint(
            "slug IS NULL OR slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'",
            name="ck_modules_slug_format",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    course_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    title: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    # Stable identifier for seeds and skill mapping. Nullable so existing rows
    # stay valid; S3 fills it from an explicit title-to-slug mapping.
    slug: Mapped[str | None] = mapped_column(
        String(170),
        nullable=True,
    )

    kind: Mapped[ModuleKind] = mapped_column(
        Enum(
            ModuleKind,
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
            native_enum=False,
            create_constraint=True,
            name="ck_modules_kind",
        ),
        default=ModuleKind.CORE,
        server_default="core",
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    sequence_order: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
    )

    estimated_minutes: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    is_published: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    course: Mapped["Course"] = relationship(
        back_populates="modules",
    )

    lessons: Mapped[list["Lesson"]] = relationship(
        back_populates="module",
        cascade="all, delete-orphan",
        order_by="Lesson.sequence_order",
    )

    skill_links: Mapped[list["ModuleSkill"]] = relationship(
        back_populates="module",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Lesson(Base):
    __tablename__ = "lessons"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    module_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("modules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    title: Mapped[str] = mapped_column(
        String(180),
        nullable=False,
    )

    slug: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    short_description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    sequence_order: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
    )

    estimated_minutes: Mapped[int] = mapped_column(
        Integer,
        default=10,
        nullable=False,
    )

    is_published: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    module: Mapped["Module"] = relationship(
        back_populates="lessons",
    )

    variants: Mapped[list["LessonVariant"]] = relationship(
        back_populates="lesson",
        cascade="all, delete-orphan",
        order_by="LessonVariant.level",
    )
    assessments: Mapped[list["Assessment"]] = relationship(
        back_populates="lesson",
        cascade="all, delete-orphan",
    )

    progress_records: Mapped[list["LessonProgress"]] = relationship(
        back_populates="lesson",
        cascade="all, delete-orphan",
    )
