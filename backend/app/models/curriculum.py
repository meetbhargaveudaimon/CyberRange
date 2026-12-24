"""Curriculum architecture models (B1, step S1).

The live copy is ``backend/app/models/curriculum.py``. It is imported by
``app.db.base`` and registered with ``Base.metadata``. A byte-identical
reference copy of the reviewed draft is kept at
``backend/drafts/s1_curriculum/models/curriculum.py``, and
``tests/test_s1_draft_static.py`` checks that the two match. The tables it maps
are created by Alembic revision ``05f4156b407b``.

Six new tables:

    learning_path_courses   where a course appears in a pathway, in what order
    skills                  10 domain rows and 40 leaf skills (docs/curriculum/03)
    skill_prerequisites     soft or hard "needs" edges between leaf skills
    module_skills           which skills a module teaches or requires
    learner_profiles        one row per user: onboarding state, self-report
    learner_path_interests  which pathways a learner follows, and how

What is deliberately NOT here (docs/curriculum/05):

    * no proficiency, score, band or evidence column anywhere (B3);
    * no "completed" or "covered" flag: coverage is derived from lesson_progress;
    * no link from learner_profiles.self_reported to the skills table, so a
      claim can never become coverage;
    * no XP column. XP stays in xp_awards, keyed by block and lesson ids.

Enum columns follow the existing convention (varchar plus a CHECK, never a
native PostgreSQL enum). Each CHECK has an explicit name so the
migration and the models agree.
"""

import enum
import uuid

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _values(enum_cls: type[enum.Enum]) -> list[str]:
    return [item.value for item in enum_cls]


def _enum(enum_cls: type[enum.Enum], name: str) -> Enum:
    """A varchar column with a named CHECK, like LearningPath.level."""
    return Enum(
        enum_cls,
        values_callable=_values,
        native_enum=False,
        create_constraint=True,
        name=name,
    )


# ---------------------------------------------------------------- placements


class CoursePathRole(str, enum.Enum):
    FOUNDATION = "foundation"
    CORE = "core"
    ELECTIVE = "elective"


class LearningPathCourse(Base):
    """A course placed in a pathway. The home (courses.learning_path_id) is
    untouched: this row only says where the course appears and in what role.
    """

    __tablename__ = "learning_path_courses"

    __table_args__ = (
        UniqueConstraint(
            "path_id",
            "course_id",
            name="uq_learning_path_courses_path_course",
        ),
        UniqueConstraint(
            "path_id",
            "sequence_order",
            name="uq_learning_path_courses_path_order",
        ),
        CheckConstraint(
            "sequence_order >= 1",
            name="ck_learning_path_courses_order_positive",
        ),
        Index("ix_learning_path_courses_course_id", "course_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    path_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("learning_paths.id", ondelete="CASCADE"),
        nullable=False,
    )

    course_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
    )

    sequence_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    role: Mapped[CoursePathRole] = mapped_column(
        _enum(CoursePathRole, "ck_learning_path_courses_role"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    learning_path: Mapped["LearningPath"] = relationship(
        back_populates="placements",
    )

    course: Mapped["Course"] = relationship(
        back_populates="placements",
    )


# -------------------------------------------------------------------- skills


class SkillKind(str, enum.Enum):
    DOMAIN = "domain"
    SKILL = "skill"


class SkillEvidenceMode(str, enum.Enum):
    KNOWLEDGE = "knowledge"
    PRACTICAL = "practical"
    RUBRIC = "rubric"


class SkillPrerequisiteStrength(str, enum.Enum):
    SOFT = "soft"
    HARD = "hard"


class ModuleSkillRelation(str, enum.Enum):
    TEACHES = "teaches"
    REQUIRES = "requires"


class Skill(Base):
    """A domain grouping row (kind 'domain') or a leaf skill (kind 'skill').

    Domains have no parent and no evidence mode and are never taught, assessed
    or required. Leaf skills have a domain parent and an evidence mode. A skill
    is retired with ``is_active = false``, never deleted or re-keyed once B3
    records evidence against it (decision D12).

    The database enforces the shape of one row. Rules that span rows are
    checked by the seed validator (S3) and its tests: a leaf's parent is a
    domain; edges and module mappings point at leaf skills only; the
    prerequisite graph has no cycle longer than two; a hard edge points at a
    skill that has available teaching content.
    """

    __tablename__ = "skills"

    __table_args__ = (
        UniqueConstraint("key", name="uq_skills_key"),
        CheckConstraint(
            "parent_id IS NULL OR parent_id <> id",
            name="ck_skills_parent_not_self",
        ),
        # domain: no parent, no evidence mode. skill: parent and evidence mode.
        CheckConstraint(
            "(kind = 'domain' AND parent_id IS NULL AND evidence_mode IS NULL)"
            " OR (kind = 'skill' AND parent_id IS NOT NULL"
            " AND evidence_mode IS NOT NULL)",
            name="ck_skills_kind_shape",
        ),
        CheckConstraint(
            "(kind = 'domain' AND key ~ '^[a-z]+$')"
            " OR (kind = 'skill' AND key ~ '^[a-z]+[.][a-z0-9]+(-[a-z0-9]+)*$')",
            name="ck_skills_key_format",
        ),
        Index("ix_skills_parent_id", "parent_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    key: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    kind: Mapped[SkillKind] = mapped_column(
        _enum(SkillKind, "ck_skills_kind"),
        nullable=False,
    )

    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("skills.id", ondelete="RESTRICT"),
        nullable=True,
    )

    evidence_mode: Mapped[SkillEvidenceMode | None] = mapped_column(
        _enum(SkillEvidenceMode, "ck_skills_evidence_mode"),
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )

    # Left empty in B1: external framework identifiers were not verified.
    framework_refs: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    parent: Mapped["Skill | None"] = relationship(
        back_populates="children",
        remote_side="Skill.id",
    )

    children: Mapped[list["Skill"]] = relationship(
        back_populates="parent",
    )

    module_links: Mapped[list["ModuleSkill"]] = relationship(
        back_populates="skill",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class SkillPrerequisite(Base):
    """``skill_id`` needs ``requires_skill_id``.

    Soft edges explain and recommend and never block. A hard edge is stricter
    and every edge, soft or hard, carries a written reason.
    """

    __tablename__ = "skill_prerequisites"

    __table_args__ = (
        UniqueConstraint(
            "skill_id",
            "requires_skill_id",
            name="uq_skill_prerequisites_edge",
        ),
        CheckConstraint(
            "skill_id <> requires_skill_id",
            name="ck_skill_prerequisites_no_self",
        ),
        CheckConstraint(
            r"rationale ~ '\S'",
            name="ck_skill_prerequisites_rationale",
        ),
        # "Who depends on this skill?"
        Index(
            "ix_skill_prerequisites_requires_skill_id",
            "requires_skill_id",
        ),
        # One edge per unordered pair: A needs B and B needs A is a cycle, so
        # the second direction is refused. Longer cycles are checked in S3.
        Index(
            "uq_skill_prerequisites_pair",
            func.least(text("skill_id"), text("requires_skill_id")),
            func.greatest(text("skill_id"), text("requires_skill_id")),
            unique=True,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    skill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"),
        nullable=False,
    )

    requires_skill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"),
        nullable=False,
    )

    strength: Mapped[SkillPrerequisiteStrength] = mapped_column(
        _enum(SkillPrerequisiteStrength, "ck_skill_prerequisites_strength"),
        default=SkillPrerequisiteStrength.SOFT,
        server_default="soft",
        nullable=False,
    )

    rationale: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    skill: Mapped["Skill"] = relationship(foreign_keys=[skill_id])

    requires_skill: Mapped["Skill"] = relationship(foreign_keys=[requires_skill_id])


class ModuleSkill(Base):
    """A module teaches or requires a skill.

    One row per (module, skill): the unique constraint stops a duplicate
    association and also stops one module both teaching and requiring the same
    skill. A skill may be taught by several modules (decision S0-A).
    """

    __tablename__ = "module_skills"

    __table_args__ = (
        UniqueConstraint(
            "module_id",
            "skill_id",
            name="uq_module_skills_module_skill",
        ),
        # "Which modules teach this skill?"
        Index("ix_module_skills_skill_relation", "skill_id", "relation"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    module_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("modules.id", ondelete="CASCADE"),
        nullable=False,
    )

    skill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"),
        nullable=False,
    )

    relation: Mapped[ModuleSkillRelation] = mapped_column(
        _enum(ModuleSkillRelation, "ck_module_skills_relation"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    module: Mapped["Module"] = relationship(
        back_populates="skill_links",
    )

    skill: Mapped["Skill"] = relationship(
        back_populates="module_links",
    )


# ------------------------------------------------------------------ learners


class OnboardingStatus(str, enum.Enum):
    NOT_STARTED = "not_started"
    SKIPPED = "skipped"
    COMPLETED = "completed"


class DiagnosticStatus(str, enum.Enum):
    """B1 allows only these two values. ``completed`` is added by B3's own
    migration, so no row can claim a finished diagnostic before it exists.
    """

    NOT_AVAILABLE = "not_available"
    SKIPPED = "skipped"


class LearnerProfile(Base):
    """What a learner has told us about themselves. All of it is CLAIMED.

    Nothing here is read by progress, XP or coverage code, and nothing here
    links to the skills table.
    """

    __tablename__ = "learner_profiles"

    __table_args__ = (
        UniqueConstraint("user_id", name="uq_learner_profiles_user"),
        CheckConstraint(
            "weekly_goal_minutes IS NULL"
            " OR (weekly_goal_minutes >= 1 AND weekly_goal_minutes <= 10080)",
            name="ck_learner_profiles_weekly_goal",
        ),
        CheckConstraint(
            "json_typeof(self_reported) = 'object'",
            name="ck_learner_profiles_self_reported_object",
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
    )

    onboarding_status: Mapped[OnboardingStatus] = mapped_column(
        _enum(OnboardingStatus, "ck_learner_profiles_onboarding_status"),
        default=OnboardingStatus.NOT_STARTED,
        server_default="not_started",
        nullable=False,
    )

    onboarding_version: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    weekly_goal_minutes: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    diagnostic_status: Mapped[DiagnosticStatus] = mapped_column(
        _enum(DiagnosticStatus, "ck_learner_profiles_diagnostic_status"),
        default=DiagnosticStatus.NOT_AVAILABLE,
        server_default="not_available",
        nullable=False,
    )

    self_reported: Mapped[dict] = mapped_column(
        JSON,
        default=dict,
        server_default=text("'{}'::json"),
        nullable=False,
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


class PathInterestState(str, enum.Enum):
    FOLLOWING = "following"
    EXPLORING = "exploring"
    ARCHIVED = "archived"


class StartMode(str, enum.Enum):
    FOUNDATIONS_FIRST = "foundations_first"
    PATHWAY_FIRST = "pathway_first"


class LearnerPathInterest(Base):
    """A learner's interest in one pathway. ``start_mode`` changes only the
    order of recommendations. It never completes, covers or awards anything.
    """

    __tablename__ = "learner_path_interests"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "path_id",
            name="uq_learner_path_interests_user_path",
        ),
        # A primary pathway must be one the learner is following.
        CheckConstraint(
            "NOT is_primary OR state = 'following'",
            name="ck_learner_path_interests_primary_following",
        ),
        # At most one primary pathway per learner.
        Index(
            "uq_learner_path_interests_one_primary",
            "user_id",
            unique=True,
            postgresql_where=text("is_primary"),
        ),
        Index("ix_learner_path_interests_path_id", "path_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    path_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("learning_paths.id", ondelete="CASCADE"),
        nullable=False,
    )

    state: Mapped[PathInterestState] = mapped_column(
        _enum(PathInterestState, "ck_learner_path_interests_state"),
        nullable=False,
    )

    is_primary: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )

    start_mode: Mapped[StartMode] = mapped_column(
        _enum(StartMode, "ck_learner_path_interests_start_mode"),
        default=StartMode.FOUNDATIONS_FIRST,
        server_default="foundations_first",
        nullable=False,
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
